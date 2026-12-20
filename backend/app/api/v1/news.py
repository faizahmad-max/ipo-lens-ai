from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.db.models import IPO, NewsSentiment
from app.db.session import get_db
from app.schemas.ipo import IPONewsItemOut

router = APIRouter(prefix="/news", tags=["IPO News & Market Feed"])


@router.get("", response_model=List[IPONewsItemOut])
def list_ipo_news(
    category: Optional[str] = Query(default=None),
    ipo_slug: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[IPONewsItemOut]:
    q = db.query(NewsSentiment).order_by(NewsSentiment.observation_timestamp.desc())
    if category:
        q = q.filter(NewsSentiment.category == category)

    rows = q.limit(limit * 2).all()

    ipo_map = {}
    ipo_ids = [r.ipo_id for r in rows if r.ipo_id]
    if ipo_ids:
        ipos = db.query(IPO).options(joinedload(IPO.company)).filter(IPO.id.in_(ipo_ids)).all()
        ipo_map = {i.id: i for i in ipos}

    results: List[IPONewsItemOut] = []
    for r in rows:
        ipo = ipo_map.get(r.ipo_id) if r.ipo_id else None
        slug = ipo.slug if ipo else None
        cname = ipo.company.name if ipo and ipo.company else None
        if ipo_slug and slug != ipo_slug:
            continue
        if search:
            s = search.lower()
            if s not in r.headline.lower() and s not in (r.summary or "").lower() and s not in (cname or "").lower():
                continue
        results.append(
            IPONewsItemOut(
                id=r.id,
                ipo_slug=slug,
                company_name=cname,
                sector=r.sector,
                category=r.category,
                headline=r.headline,
                summary=r.summary,
                source=r.source,
                source_url=r.source_url,
                sentiment_score=r.sentiment_score,
                publication_timestamp=r.publication_timestamp,
                observation_timestamp=r.observation_timestamp,
            )
        )
        if len(results) >= limit:
            break
    return results
