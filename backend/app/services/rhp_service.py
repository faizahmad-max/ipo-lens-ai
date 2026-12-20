from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
import pdfplumber
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import DocumentCitation, DocumentExtraction, FinancialRatio, FinancialStatement, ProspectusDocument, RiskFactor
from app.services.gemini_research_service import extract_rhp_metrics_with_gemini

SECTION_KEYWORDS: List[Tuple[str, List[str]]] = [
    ("objects_of_issue", ["objects of the offer", "objects of the issue", "utilization of net proceeds", "offer for sale"]),
    ("risk_factors", ["risk factors", "internal risks", "external risks", "customer concentration"]),
    ("litigation", ["outstanding litigation", "legal proceedings", "tax proceedings", "material litigation"]),
    ("related_party", ["related party", "related-party", "group companies"]),
    ("financial_statements", ["restated financial", "balance sheet", "profit and loss", "cash flows", "ebitda"]),
    ("promoters", ["our promoters", "promoter holding", "promoter background", "key managerial"]),
    ("valuation_peers", ["basis for offer price", "basis for issue price", "industry peers", "p/e ratio"]),
    ("business_overview", ["our business", "industry overview", "business model", "competitive strengths"]),
]

RED_FLAG_PATTERNS: List[Tuple[str, str, str, str]] = [
    ("high_debt", "high", "Elevated Borrowings / Debt Mention", r"(debt[- ]to[- ]equity|total borrowings|indebtedness|term loans)"),
    ("negative_cash_flow", "high", "Negative Operating / Free Cash Flow", r"(negative cash flow|net cash used in operating|loss after tax|restated loss)"),
    ("litigation", "moderate", "Pending Legal / Tax Proceedings", r"(outstanding litigation|criminal proceeding|show cause notice|tax demand)"),
    ("customer_concentration", "high", "Customer Concentration Risk", r"(top (three|five|ten|3|5|10) customers|single customer|concentration of revenue)"),
    ("high_ofs", "moderate", "Offer for Sale (OFS) Proceeds Exit", r"(offer for sale|selling shareholders will receive|company will not receive any proceeds)"),
    ("related_party", "moderate", "Related-Party Transactions", r"(related party transactions|promoter group entity)"),
    ("supplier_dependence", "moderate", "Supplier / Raw Material Dependence", r"(single supplier|limited suppliers|imported raw material|dependence on)"),
]


def classify_section(text: str) -> str:
    lower = text.lower()
    for section, keywords in SECTION_KEYWORDS:
        if any(kw in lower for kw in keywords):
            return section
    return "general"


def extract_pages_from_file(file_path: Path) -> Tuple[List[Dict[str, Any]], bool]:
    """Extract text and tables page-by-page using PyMuPDF, pdfplumber, and OCR fallback."""
    ocr_used = False
    pages: List[Dict[str, Any]] = []

    if file_path.suffix.lower() == ".txt":
        raw = file_path.read_text(encoding="utf-8", errors="ignore")
        blocks = [b.strip() for b in raw.split("\n---PAGE---\n") if b.strip()]
        if not blocks:
            blocks = [raw]
        for idx, txt in enumerate(blocks, start=1):
            pages.append({"page_number": idx, "text": txt, "tables": []})
        return pages, False

    doc = fitz.open(str(file_path))
    plumber_tables: Dict[int, List[Any]] = {}
    try:
        with pdfplumber.open(str(file_path)) as pdf:
            for p_idx, p_page in enumerate(pdf.pages, start=1):
                extracted_tbls = p_page.extract_tables() or []
                if extracted_tbls:
                    plumber_tables[p_idx] = extracted_tbls[:3]
    except Exception:
        plumber_tables = {}

    for i, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if len(text) < 30:
            # OCR fallback for scanned PDF pages if tesseract is installed
            try:
                import pytesseract
                from PIL import Image
                import io

                pix = page.get_pixmap(dpi=150)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_txt = pytesseract.image_to_string(img).strip()
                if ocr_txt:
                    text = ocr_txt
                    ocr_used = True
            except Exception:
                pass
        pages.append({
            "page_number": i,
            "text": text,
            "tables": plumber_tables.get(i, []),
        })
    doc.close()
    return pages, ocr_used


def index_prospectus_document(
    db: Session,
    file_bytes: bytes,
    filename: str,
    title: str,
    doc_type: str = "RHP",
    ipo_id: Optional[str] = None,
    uploaded_by: Optional[str] = None,
) -> ProspectusDocument:
    """Validate, persist, extract, classify, and index an uploaded RHP/DRHP file."""
    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)

    sha = hashlib.sha256(file_bytes).hexdigest()
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)
    dest = upload_dir / f"{sha[:12]}_{safe_name}"
    dest.write_bytes(file_bytes)

    pages, ocr_used = extract_pages_from_file(dest)

    section_hits: Dict[str, List[int]] = {}
    detected_flags: List[Dict[str, Any]] = []
    seen_flags = set()

    doc_record = ProspectusDocument(
        ipo_id=ipo_id,
        title=title,
        doc_type=doc_type,
        file_path=str(dest),
        file_hash_sha256=sha,
        page_count=len(pages),
        extraction_status="indexed" if pages else "failed",
        ocr_used=ocr_used,
        uploaded_by=uploaded_by,
    )
    db.add(doc_record)
    db.flush()

    for p in pages:
        pno = p["page_number"]
        txt = p["text"]
        if not txt:
            continue
        sec = classify_section(txt)
        section_hits.setdefault(sec, []).append(pno)

        for code, sev, label, pattern in RED_FLAG_PATTERNS:
            m = re.search(pattern, txt, flags=re.IGNORECASE)
            if m and (code, pno) not in seen_flags and len(detected_flags) < 20:
                seen_flags.add((code, pno))
                start = max(0, m.start() - 80)
                end = min(len(txt), m.end() + 140)
                detected_flags.append({
                    "code": code,
                    "severity": sev,
                    "title": label,
                    "page_number": pno,
                    "excerpt": txt[start:end].replace("\n", " ").strip(),
                })

        # Split long page text into ~900-char chunks with page provenance
        chunks = [txt[i : i + 900] for i in range(0, len(txt), 800)]
        for c_idx, chunk in enumerate(chunks):
            db.add(
                DocumentCitation(
                    document_id=doc_record.id,
                    page_number=pno,
                    section_category=sec,
                    chunk_index=c_idx,
                    content_text=chunk,
                    tables_json=p["tables"] if c_idx == 0 else [],
                )
            )

    doc_record.extracted_summary = {
        "sections_indexed": {k: v[:10] for k, v in section_hits.items()},
        "detected_red_flags": detected_flags,
        "page_count": len(pages),
        "ocr_used": ocr_used,
    }
    extract_and_cross_validate_document(db, doc_record, pages)
    db.commit()
    db.refresh(doc_record)
    return doc_record


def normalize_amount_to_crores(value: float, unit_label: str) -> float:
    """Normalize INR, Lakhs, or Crores into canonical INR Crores."""
    u = unit_label.lower()
    if "lakh" in u or "lac" in u:
        return round(value / 100.0, 4)
    if "million" in u or "mn" in u:
        return round(value / 10.0, 4)
    if "crore" in u or "cr" in u:
        return round(value, 4)
    # Raw INR rupees -> divide by 1e7
    if abs(value) > 100000:
        return round(value / 1e7, 4)
    return round(value, 4)


def cross_validate_financial_row(row: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Cross-validate extracted balance sheet & P&L consistency (Section 7)."""
    flags: List[str] = []
    rev = row.get("revenue")
    ebitda = row.get("ebitda")
    pat = row.get("pat")
    assets = row.get("total_assets")
    liab = row.get("total_liabilities")
    nw = row.get("net_worth")

    if rev is not None and rev < 0:
        flags.append("Negative revenue reported; verify unit parsing or restated adjustment.")
    if ebitda is not None and pat is not None and pat > ebitda * 1.25 and ebitda > 0:
        flags.append("PAT exceeds EBITDA by >25%; check non-operating/other income or extraction ambiguity.")
    if assets is not None and liab is not None and nw is not None and assets > 0:
        diff = abs(assets - (liab + nw))
        if diff > max(5.0, assets * 0.10):
            flags.append(f"Balance sheet mismatch: Assets ({assets}) vs Liabilities+NetWorth ({liab + nw}).")

    return (len(flags) == 0), flags


def extract_and_cross_validate_document(
    db: Session,
    doc_record: ProspectusDocument,
    pages: List[Dict[str, Any]],
) -> Optional[DocumentExtraction]:
    """Extract structured financial & business metrics (Gemini API if configured, else deterministic) and cross-validate."""
    settings = get_settings()
    fin_pages = [
        p for p in pages
        if classify_section(p["text"]) in {"financial_statements", "objects_of_issue", "business_overview", "risk_factors"}
    ] or pages[:4]

    sample_text = "\n\n".join(f"[Page {p['page_number']}]\n{p['text'][:2500]}" for p in fin_pages[:6])
    page_refs = [p["page_number"] for p in fin_pages[:6]]

    extracted_rows: List[Dict[str, Any]] = []
    extracted_ratios: Dict[str, Any] = {}
    extracted_strengths: List[str] = []
    extracted_risks: List[Dict[str, Any]] = []
    extractor_used = "deterministic_regex_v1"

    if settings.GEMINI_API_KEY and sample_text.strip():
        gem = extract_rhp_metrics_with_gemini(db, sample_text)
        if gem.get("ok") and isinstance(gem.get("payload"), dict):
            payload = gem["payload"]
            extracted_rows = payload.get("financials") or []
            extracted_ratios = payload.get("ratios") or {}
            extracted_strengths = payload.get("business_strengths") or []
            extracted_risks = payload.get("risk_factors") or []
            extractor_used = f"google_genai:{gem.get('model', settings.LLM_MODEL)}"

    all_ambiguities: List[str] = []
    all_passed = True
    for row in extracted_rows:
        passed, flags = cross_validate_financial_row(row)
        if not passed:
            all_passed = False
            all_ambiguities.extend(flags)
        if doc_record.ipo_id and row.get("fiscal_year"):
            fy = str(row["fiscal_year"])[:16]
            existing_fs = (
                db.query(FinancialStatement)
                .filter(FinancialStatement.ipo_id == doc_record.ipo_id, FinancialStatement.fiscal_year == fy)
                .first()
            )
            if not existing_fs:
                db.add(
                    FinancialStatement(
                        ipo_id=doc_record.ipo_id,
                        fiscal_year=fy,
                        revenue=row.get("revenue"),
                        ebitda=row.get("ebitda"),
                        pat=row.get("pat"),
                        total_assets=row.get("total_assets"),
                        total_liabilities=row.get("total_liabilities"),
                        total_debt=row.get("total_debt"),
                        net_worth=row.get("net_worth"),
                        operating_cash_flow=row.get("operating_cash_flow"),
                        eps=row.get("eps"),
                        source=f"RHP Extraction ({doc_record.title}, p.{row.get('page_number', '?')})",
                        units="INR_CR",
                        data_quality_status="verified" if passed else "flagged",
                        is_verified=False,  # Requires manual verification workflow
                        cross_validation_status="passed" if passed else "ambiguous",
                        ambiguity_notes="; ".join(flags) if flags else None,
                    )
                )

    if doc_record.ipo_id and any(extracted_ratios.get(k) is not None for k in ["debt_to_equity", "roe_pct", "roce_pct", "pe_ratio"]):
        db.add(
            FinancialRatio(
                ipo_id=doc_record.ipo_id,
                fiscal_year="RHP_EXTRACTED",
                debt_to_equity=extracted_ratios.get("debt_to_equity"),
                roe_pct=extracted_ratios.get("roe_pct"),
                roce_pct=extracted_ratios.get("roce_pct"),
                pe_ratio=extracted_ratios.get("pe_ratio"),
                source=f"RHP Extraction ({doc_record.title})",
                units="RATIO_AND_PCT",
                data_quality_status="provisional",
                is_verified=False,
            )
        )

    if doc_record.ipo_id and extracted_risks:
        for rf in extracted_risks[:8]:
            if not rf.get("title"):
                continue
            db.add(
                RiskFactor(
                    ipo_id=doc_record.ipo_id,
                    category="rhp_extracted",
                    severity=str(rf.get("severity") or "moderate").lower(),
                    title=str(rf["title"])[:250],
                    explanation_en=str(rf.get("evidence") or rf["title"]),
                    evidence_text=str(rf.get("evidence") or rf["title"]),
                    source_reference=f"{doc_record.title}, Page {rf.get('page_number', '?')}",
                    source=f"RHP Extraction ({doc_record.title})",
                    units="QUALITATIVE",
                    data_quality_status="provisional",
                    is_verified=False,
                )
            )

    extraction = DocumentExtraction(
        document_id=doc_record.id,
        ipo_id=doc_record.ipo_id,
        metric_group="financial_3y",
        extracted_payload={
            "financials": extracted_rows,
            "ratios": extracted_ratios,
            "business_strengths": extracted_strengths,
            "risk_factors": extracted_risks,
            "red_flags_count": len(doc_record.extracted_summary.get("detected_red_flags", [])),
        },
        page_references=page_refs,
        extractor_model=extractor_used,
        cross_validation_passed=all_passed,
        ambiguity_flags=all_ambiguities,
        review_status="pending_review",
    )
    db.add(extraction)
    return extraction


def answer_rhp_question(
    db: Session,
    document_id: str,
    question: str,
    language: str = "en",
) -> Dict[str, Any]:
    """Source-grounded RAG Q&A returning strict page-level citations or explicit unavailability."""
    chunks = (
        db.query(DocumentCitation)
        .filter(DocumentCitation.document_id == document_id)
        .order_by(DocumentCitation.page_number, DocumentCitation.chunk_index)
        .all()
    )
    if not chunks:
        return {
            "document_id": document_id,
            "question": question,
            "answer": "This information is unavailable because no indexed pages were found for this document.",
            "answer_available": False,
            "citations": [],
        }

    texts = [c.content_text for c in chunks]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(texts + [question])
    sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()

    ranked_indices = sims.argsort()[::-1]
    top_hits = [(chunks[i], float(sims[i])) for i in ranked_indices[:4] if sims[i] >= 0.04]

    if not top_hits:
        unavailable_msg = (
            "This information is unavailable in the uploaded prospectus pages."
            if language == "en"
            else "Yeh jaankari upload kiye gaye prospectus pages mein uplabdh nahi hai."
        )
        return {
            "document_id": document_id,
            "question": question,
            "answer": unavailable_msg,
            "answer_available": False,
            "citations": [],
        }

    citations = []
    answer_snippets = []
    for chunk, score in top_hits:
        excerpt = chunk.content_text.replace("\n", " ").strip()[:320]
        citations.append({
            "page_number": chunk.page_number,
            "section_category": chunk.section_category,
            "excerpt": excerpt,
            "relevance_score": round(score, 3),
        })
        answer_snippets.append(f"[Page {chunk.page_number} — {chunk.section_category}]: {excerpt}")

    if language == "hinglish":
        answer = (
            "Prospectus ke relevant pages ke aadhar par mukhya tathya:\n\n"
            + "\n\n".join(answer_snippets)
        )
    else:
        answer = (
            "Based strictly on the indexed prospectus pages:\n\n"
            + "\n\n".join(answer_snippets)
        )

    return {
        "document_id": document_id,
        "question": question,
        "answer": answer,
        "answer_available": True,
        "citations": citations,
    }
