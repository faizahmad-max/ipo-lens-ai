from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import APILog, DataSource

RESEARCH_SYSTEM_PROMPT = """You are IPO Lens AI's Financial Research Assistant for Indian IPOs (NSE, BSE, Mainboard & SME).

STRICT RULES:
1. Prioritise reliable official Indian primary-market sources: NSE India (nseindia.com), BSE India (bseindia.com), SEBI filings (sebi.gov.in), and official company DRHP/RHP prospectuses.
2. NEVER invent, estimate, or fabricate fictional financial numbers (revenue, PAT, EPS, debt, P/E, subscription multiples, or issue prices).
3. If any figure or fact cannot be verified from grounded search results, explicitly state that the information is unavailable or unverified.
4. NEVER give buy, sell, apply, or avoid investment advice, and NEVER cite or display Grey Market Premium (GMP).
5. Present clear, structured, factual answers with source context."""


def _classify_gemini_error(exc: Exception) -> Dict[str, Any]:
    """Classify Gemini API errors cleanly for UI and Admin diagnostics (never leaking API keys)."""
    msg = str(exc)
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None) or 500
        status = str(getattr(exc, "status", "") or "").upper()
        if code == 429 or "RESOURCE_EXHAUSTED" in status or "quota" in msg.lower():
            return {
                "error_type": "quota_exceeded",
                "status_code": 429,
                "message": "Gemini API quota exhausted (429 RESOURCE_EXHAUSTED). Verify your Google AI Studio plan/billing or retry after quota reset.",
            }
        if code in {401, 403} or "PERMISSION_DENIED" in status or "API_KEY_INVALID" in msg.upper():
            return {
                "error_type": "authentication_failed",
                "status_code": code,
                "message": "Gemini API authentication failed. Check server-side GEMINI_API_KEY configuration.",
            }
        if code == 404 or "NOT_FOUND" in status:
            return {
                "error_type": "model_unavailable",
                "status_code": 404,
                "message": f"Configured Gemini model is unavailable ({msg[:180]}). Update LLM_MODEL in server environment.",
            }
        return {
            "error_type": "api_error",
            "status_code": code,
            "message": f"Gemini API error ({code} {status}): {msg[:240]}",
        }
    return {
        "error_type": "connection_error",
        "status_code": 503,
        "message": f"Unable to reach Gemini API: {msg[:240]}",
    }


def _log_gemini_call(
    db: Session,
    endpoint: str,
    status_code: Optional[int],
    success: bool,
    latency_ms: float,
    error_message: Optional[str] = None,
) -> None:
    """Record API call telemetry ONLY (never stores Google Search grounded responses in financial tables)."""
    db.add(
        APILog(
            provider="gemini",
            endpoint=endpoint,
            method="POST",
            status_code=status_code,
            success=success,
            latency_ms=latency_ms,
            error_message=error_message,
        )
    )
    ds = db.query(DataSource).filter(DataSource.name.ilike("%Gemini%")).first()
    if ds:
        ds.api_quota_used = (ds.api_quota_used or 0) + 1
        ds.last_sync_at = datetime.now(timezone.utc)
        ds.last_status = "connected" if success else "error"
        ds.last_error = error_message
    db.commit()


def run_grounded_financial_research(
    db: Session,
    query: str,
    ipo_name: Optional[str] = None,
    language: str = "en",
) -> Dict[str, Any]:
    """Execute user-initiated financial research with Google Search Grounding.

    NOTE: Responses are returned ephemerally to the user and are NEVER
    automatically collected or stored in the financial database (Section 10).
    """
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return {
            "ok": False,
            "error_type": "not_configured",
            "status_code": 503,
            "error_message": "GEMINI_API_KEY is not configured on the backend server.",
            "answer": None,
            "sources": [],
            "web_search_queries": [],
            "search_entry_point_html": None,
            "model_used": settings.LLM_MODEL,
            "grounded": False,
        }

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    lang_note = (
        "Respond in clear, simple Hinglish (Hindi written in Latin script mixed with standard English financial terms)."
        if language == "hinglish"
        else "Respond in clear, concise professional English."
    )
    full_prompt = f"{lang_note}\n\n"
    if ipo_name:
        full_prompt += f"Target IPO / Company Context: {ipo_name}\n"
    full_prompt += (
        f"User Financial Research Question: {query}\n"
        "Remember: Prioritize NSE, BSE, SEBI, and official RHP filings. Do not fabricate numbers or mention GMP."
    )

    candidate_models = [settings.LLM_MODEL]
    for fallback in ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.8-flash"]:
        if fallback not in candidate_models:
            candidate_models.append(fallback)

    last_err_info: Dict[str, Any] = {}
    for model_name in candidate_models:
        t0 = time.monotonic()
        try:
            config = types.GenerateContentConfig(
                system_instruction=RESEARCH_SYSTEM_PROMPT,
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.0,
            )
            response = client.models.generate_content(
                model=model_name,
                contents=full_prompt,
                config=config,
            )
            latency = round((time.monotonic() - t0) * 1000.0, 2)
            _log_gemini_call(db, f"generate_content/{model_name}:grounded", 200, True, latency)

            answer_text = (response.text or "").strip()
            sources: List[Dict[str, str]] = []
            web_queries: List[str] = []
            search_entry_html: Optional[str] = None

            if response.candidates:
                gm = getattr(response.candidates[0], "grounding_metadata", None)
                if gm:
                    if gm.web_search_queries:
                        web_queries = [str(q) for q in gm.web_search_queries]
                    if gm.grounding_chunks:
                        seen_urls = set()
                        for ch in gm.grounding_chunks:
                            web = getattr(ch, "web", None)
                            if web and getattr(web, "uri", None):
                                uri = str(web.uri)
                                if uri not in seen_urls:
                                    seen_urls.add(uri)
                                    sources.append({
                                        "title": str(getattr(web, "title", None) or uri),
                                        "url": uri,
                                    })
                    sep = getattr(gm, "search_entry_point", None)
                    if sep and getattr(sep, "rendered_content", None):
                        search_entry_html = str(sep.rendered_content)

            if not answer_text:
                answer_text = "Information unavailable from grounded search results for this query."

            return {
                "ok": True,
                "error_type": None,
                "status_code": 200,
                "error_message": None,
                "answer": answer_text,
                "sources": sources,
                "web_search_queries": web_queries,
                "search_entry_point_html": search_entry_html,
                "model_used": model_name,
                "grounded": True,
                "persisted_to_financial_db": False,
            }
        except Exception as exc:
            latency = round((time.monotonic() - t0) * 1000.0, 2)
            err_info = _classify_gemini_error(exc)
            _log_gemini_call(db, f"generate_content/{model_name}:grounded", err_info["status_code"], False, latency, err_info["message"])
            last_err_info = err_info
            # Only retry next model if model was 404 NOT_FOUND; stop immediately on auth/quota
            if err_info["error_type"] != "model_unavailable":
                break

    return {
        "ok": False,
        "error_type": last_err_info.get("error_type"),
        "status_code": last_err_info.get("status_code"),
        "error_message": last_err_info.get("message"),
        "answer": None,
        "sources": [],
        "web_search_queries": [],
        "search_entry_point_html": None,
        "model_used": settings.LLM_MODEL,
        "grounded": False,
    }


def extract_rhp_metrics_with_gemini(
    db: Session,
    text_excerpt: str,
) -> Dict[str, Any]:
    """Extract Revenue, Profit, Debt, EPS, Ratios, Strengths & Risks from authorised RHP text using official GenAI SDK."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return {"ok": False, "error": "GEMINI_API_KEY not configured.", "payload": None}

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    prompt = (
        "Extract ONLY explicitly verified facts and numbers (normalized to INR Crores where applicable, EPS in INR) "
        "from the authorised RHP prospectus excerpt below. NEVER invent, interpolate, or estimate missing numbers; "
        "use null when unavailable. Return valid JSON matching:\n"
        "{\n"
        '  "financials": [{"fiscal_year": "FY25", "revenue": null, "ebitda": null, "pat": null, "total_debt": null, "total_assets": null, "total_liabilities": null, "net_worth": null, "operating_cash_flow": null, "eps": null, "page_number": 1}],\n'
        '  "ratios": {"debt_to_equity": null, "roe_pct": null, "roce_pct": null, "pe_ratio": null},\n'
        '  "business_strengths": ["..."],\n'
        '  "risk_factors": [{"title": "...", "severity": "moderate", "evidence": "...", "page_number": 1}]\n'
        "}\n\n"
        f"PROSPECTUS EXCERPT:\n{text_excerpt[:16000]}"
    )

    t0 = time.monotonic()
    try:
        resp = client.models.generate_content(
            model=settings.LLM_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
        latency = round((time.monotonic() - t0) * 1000.0, 2)
        _log_gemini_call(db, f"generate_content/{settings.LLM_MODEL}:rhp_extract", 200, True, latency)
        txt = resp.text or ""
        m = re.search(r"\{.*\}", txt, flags=re.DOTALL)
        if not m:
            return {"ok": False, "error": "No structured JSON returned by Gemini.", "payload": None}
        return {"ok": True, "model": settings.LLM_MODEL, "payload": json.loads(m.group(0))}
    except Exception as exc:
        latency = round((time.monotonic() - t0) * 1000.0, 2)
        err = _classify_gemini_error(exc)
        _log_gemini_call(db, f"generate_content/{settings.LLM_MODEL}:rhp_extract", err["status_code"], False, latency, err["message"])
        return {"ok": False, "error": err["message"], "error_type": err["error_type"], "payload": None}


def test_gemini_connection(db: Session) -> Dict[str, Any]:
    """Live diagnostic check for Admin API Connection Testing page."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return {
            "provider": "gemini",
            "configured": False,
            "connected": False,
            "basic_generation_ok": False,
            "grounding_available": False,
            "error_type": "not_configured",
            "error": "GEMINI_API_KEY is empty in server environment.",
        }

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    t0 = time.monotonic()
    listed_models: List[str] = []
    try:
        listed_models = [
            m.name.replace("models/", "")
            for m in client.models.list()
            if "generateContent" in (m.supported_actions or [])
        ][:8]
    except Exception as exc:
        latency = round((time.monotonic() - t0) * 1000.0, 2)
        err = _classify_gemini_error(exc)
        _log_gemini_call(db, "models.list", err["status_code"], False, latency, err["message"])
        return {
            "provider": "gemini",
            "configured": True,
            "connected": False,
            "basic_generation_ok": False,
            "grounding_available": False,
            **err,
            "error": err["message"],
        }

    # 1. Test standard generation (used for RHP extraction)
    basic_ok = False
    basic_err: Optional[str] = None
    active_model = settings.LLM_MODEL
    t1 = time.monotonic()
    try:
        r_basic = client.models.generate_content(model=active_model, contents="Reply OK.")
        basic_ok = bool((r_basic.text or "").strip())
        _log_gemini_call(db, f"generate_content/{active_model}:basic", 200, True, round((time.monotonic() - t1) * 1000.0, 2))
    except Exception as exc:
        err_b = _classify_gemini_error(exc)
        basic_err = err_b["message"]
        _log_gemini_call(db, f"generate_content/{active_model}:basic", err_b["status_code"], False, round((time.monotonic() - t1) * 1000.0, 2), basic_err)

    # 2. Test Google Search Grounding
    res = run_grounded_financial_research(db, "Confirm official SEBI India domain.")
    return {
        "provider": "gemini",
        "configured": True,
        "connected": True,
        "basic_generation_ok": basic_ok,
        "grounding_available": bool(res["ok"]),
        "available_models": listed_models,
        "active_model": res.get("model_used") or active_model,
        "error_type": res.get("error_type"),
        "status_code": res.get("status_code") or (200 if basic_ok else 503),
        "error": res.get("error_message") or basic_err,
    }
