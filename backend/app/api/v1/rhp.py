from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user
from app.core.config import get_settings
from app.db.models import ProspectusDocument, User
from app.db.session import get_db
from app.schemas.rhp import RHPDocumentOut, RHPQuestionRequest, RHPQuestionResponse
from app.services.rhp_service import answer_rhp_question, index_prospectus_document

router = APIRouter(prefix="/rhp", tags=["AI RHP Document Analyzer"])

ALLOWED_EXTENSIONS = {".pdf", ".txt"}


@router.get("/documents", response_model=List[RHPDocumentOut])
def list_documents(db: Session = Depends(get_db)) -> List[RHPDocumentOut]:
    docs = db.query(ProspectusDocument).order_by(ProspectusDocument.created_at.desc()).limit(50).all()
    return [
        RHPDocumentOut(
            id=d.id,
            ipo_id=d.ipo_id,
            title=d.title,
            doc_type=d.doc_type,
            page_count=d.page_count,
            extraction_status=d.extraction_status,
            ocr_used=d.ocr_used,
            extracted_summary=d.extracted_summary,
            created_at=d.created_at,
        )
        for d in docs
    ]


@router.post("/upload", response_model=RHPDocumentOut)
async def upload_prospectus(
    file: UploadFile = File(...),
    title: str = Form(...),
    doc_type: str = Form(default="RHP"),
    ipo_id: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
) -> RHPDocumentOut:
    settings = get_settings()
    filename = file.filename or "prospectus.pdf"
    ext = "." + filename.split(".")[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only PDF and TXT prospectus documents are permitted.")

    raw_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")
    if len(raw_bytes) < 10:
        raise HTTPException(status_code=400, detail="Uploaded file appears empty.")

    doc = index_prospectus_document(
        db=db,
        file_bytes=raw_bytes,
        filename=filename,
        title=title.strip(),
        doc_type=doc_type.strip(),
        ipo_id=ipo_id or None,
        uploaded_by=user.id if user else None,
    )
    return RHPDocumentOut(
        id=doc.id,
        ipo_id=doc.ipo_id,
        title=doc.title,
        doc_type=doc.doc_type,
        page_count=doc.page_count,
        extraction_status=doc.extraction_status,
        ocr_used=doc.ocr_used,
        extracted_summary=doc.extracted_summary,
        created_at=doc.created_at,
    )


@router.post("/ask", response_model=RHPQuestionResponse)
def ask_prospectus(payload: RHPQuestionRequest, db: Session = Depends(get_db)) -> RHPQuestionResponse:
    doc = db.query(ProspectusDocument).filter(ProspectusDocument.id == payload.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Prospectus document not found.")
    ans = answer_rhp_question(db, payload.document_id, payload.question, language=payload.language)
    return RHPQuestionResponse(**ans)
