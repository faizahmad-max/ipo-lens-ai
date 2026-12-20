from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.models import IPO, Notification, User, Watchlist
from app.db.session import get_db
from app.schemas.auth import NotificationOut, WatchlistItemOut, WatchlistToggleRequest
from app.services.auth_service import get_user_plan
from app.services.notification_service import create_factual_notification

router = APIRouter(prefix="/watchlists", tags=["Watchlist & Notifications"])


@router.get("", response_model=List[WatchlistItemOut])
def get_watchlist(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> List[WatchlistItemOut]:
    rows = db.query(Watchlist).filter(Watchlist.user_id == user.id).order_by(Watchlist.created_at.desc()).all()
    out: List[WatchlistItemOut] = []
    for w in rows:
        ipo = db.query(IPO).options(joinedload(IPO.company), joinedload(IPO.dates)).filter(IPO.id == w.ipo_id).first()
        if not ipo:
            continue
        out.append(
            WatchlistItemOut(
                id=w.id,
                ipo_id=ipo.id,
                ipo_slug=ipo.slug,
                company_name=ipo.company.name if ipo.company else ipo.slug,
                status=ipo.status,
                open_date=ipo.dates.open_date.isoformat() if ipo.dates and ipo.dates.open_date else None,
                close_date=ipo.dates.close_date.isoformat() if ipo.dates and ipo.dates.close_date else None,
                listing_date=ipo.dates.listing_date.isoformat() if ipo.dates and ipo.dates.listing_date else None,
                notes=w.notes,
                created_at=w.created_at,
            )
        )
    return out


@router.post("/toggle")
def toggle_watchlist(
    payload: WatchlistToggleRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ipo = db.query(IPO).options(joinedload(IPO.company)).filter((IPO.id == payload.ipo_id) | (IPO.slug == payload.ipo_id)).first()
    if not ipo:
        raise HTTPException(status_code=404, detail="IPO not found.")

    existing = db.query(Watchlist).filter(Watchlist.user_id == user.id, Watchlist.ipo_id == ipo.id).first()
    if existing:
        db.delete(existing)
        db.commit()
        return {"watchlisted": False, "ipo_id": ipo.id}

    plan = get_user_plan(db, user.id)
    current_count = db.query(Watchlist).filter(Watchlist.user_id == user.id).count()
    if plan == "free" and current_count >= 5:
        raise HTTPException(status_code=403, detail="Free plan supports up to 5 watchlisted IPOs.")

    item = Watchlist(
        user_id=user.id,
        ipo_id=ipo.id,
        notes=payload.notes,
        alert_on_open=payload.alert_on_open,
        alert_on_subscription=payload.alert_on_subscription,
        alert_on_listing=payload.alert_on_listing,
    )
    db.add(item)
    db.commit()

    cname = ipo.company.name if ipo.company else ipo.slug
    create_factual_notification(
        db,
        user_id=user.id,
        ipo_id=ipo.id,
        event_type="watchlist_added",
        title=f"Added {cname} to Watchlist",
        message=f"Factual milestone alerts enabled for {cname} (current status: {ipo.status}).",
    )
    return {"watchlisted": True, "ipo_id": ipo.id}


@router.get("/notifications", response_model=List[NotificationOut])
def get_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> List[NotificationOut]:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"ok": True}
