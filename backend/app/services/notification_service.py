from __future__ import annotations

from typing import List

from sqlalchemy.orm import Session

from app.db.models import Notification, Watchlist


def create_factual_notification(
    db: Session,
    user_id: str,
    event_type: str,
    title: str,
    message: str,
    ipo_id: str | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        ipo_id=ipo_id,
        event_type=event_type,
        title=title,
        message=message,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def dispatch_ipo_event_notifications(
    db: Session,
    ipo_id: str,
    event_type: str,
    title: str,
    message: str,
) -> int:
    """Notify all users watching this IPO with factual milestone alerts."""
    watchers: List[Watchlist] = db.query(Watchlist).filter(Watchlist.ipo_id == ipo_id).all()
    count = 0
    for w in watchers:
        db.add(
            Notification(
                user_id=w.user_id,
                ipo_id=ipo_id,
                event_type=event_type,
                title=title,
                message=message,
            )
        )
        count += 1
    db.commit()
    return count
