from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class RHPDocumentOut(BaseModel):
    id: str
    ipo_id: Optional[str] = None
    title: str
    doc_type: str
    page_count: int
    extraction_status: str
    ocr_used: bool
    extracted_summary: Dict[str, Any]
    created_at: datetime


class RHPQuestionRequest(BaseModel):
    document_id: str
    question: str = Field(..., min_length=3, max_length=1000)
    language: str = "en"  # en | hinglish


class CitationOut(BaseModel):
    page_number: int
    section_category: str
    excerpt: str
    relevance_score: float


class RHPQuestionResponse(BaseModel):
    document_id: str
    question: str
    answer: str
    answer_available: bool
    citations: List[CitationOut]
    disclaimer: str = (
        "Answers are strictly grounded in extracted prospectus text with page-level citations. "
        "Verify against the official SEBI/Exchange RHP before making decisions."
    )
