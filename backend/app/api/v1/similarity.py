from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.db.models import IPO, MarketSnapshot, NewsSentiment
from app.db.session import get_db
from app.schemas.similarity import SimilarityResponseOut
from app.services.prediction_service import extract_ipo_feature_record
from ml.similarity import find_similar_historical_ipos

router = APIRouter(prefix="/similarity", tags=["Historical Similarity Engine"])


@router.get("/{slug}", response_model=SimilarityResponseOut)
def get_similar_ipos(
    slug: str,
    top_k: int = Query(default=6, ge=1, le=12),
    db: Session = Depends(get_db),
) -> SimilarityResponseOut:
    ipo = (
        db.query(IPO)
        .options(
            joinedload(IPO.company),
            joinedload(IPO.financial_statements),
            joinedload(IPO.financial_ratios),
            joinedload(IPO.subscription_snapshots),
            joinedload(IPO.risk_factors),
        )
        .filter(IPO.slug == slug)
        .first()
    )
    if not ipo:
        raise HTTPException(status_code=404, detail=f"IPO '{slug}' not found.")

    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    latest_sent = db.query(NewsSentiment).filter(NewsSentiment.ipo_id == ipo.id).first()
    rec = extract_ipo_feature_record(ipo, latest_mkt, latest_sent)
    industry = ipo.company.industry if ipo.company else "General"

    result = find_similar_historical_ipos(
        target_record=rec,
        target_ipo_id=ipo.id,
        target_industry=industry,
        top_k=top_k,
        board_scope=ipo.board_type,
    )
    return SimilarityResponseOut(**result)
