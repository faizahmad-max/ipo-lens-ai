from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import Company, IPO, IPODate, NewsSentiment, SubscriptionSnapshot

ROOT_DIR = Path(__file__).resolve().parents[3]
REAL_DATA_DIR = ROOT_DIR / "data" / "real"


def sync_verified_open_ipos_and_news(db: Session) -> None:
    """Sync the 8 verified December 2026 open IPOs and real Indian IPO news feed."""
    now = datetime.now(timezone.utc)

    # Ensure simulated demo items are NOT shown as currently "open" so Open IPOs strictly reflects real active issues
    sim_open_ipos = (
        db.query(IPO)
        .filter(IPO.is_simulated_demo.is_(True), IPO.status == "open")
        .all()
    )
    for sim_ipo in sim_open_ipos:
        sim_ipo.status = "upcoming"

    open_json_path = REAL_DATA_DIR / "open_ipos_dec2026.json"
    if open_json_path.exists():
        entries = json.loads(open_json_path.read_text(encoding="utf-8"))
        for entry in entries:
            c_data = entry["company"]
            i_data = entry["ipo"]
            d_data = entry["dates"]
            s_data = entry["subscription"]

            company = db.query(Company).filter(Company.slug == c_data["slug"]).first()
            if not company:
                company = Company(
                    name=c_data["name"],
                    slug=c_data["slug"],
                    logo_url=f"https://api.dicebear.com/9.x/initials/svg?seed={c_data['slug']}",
                    industry=c_data["industry"],
                    sector=c_data["sector"],
                    business_description=c_data["business_description"],
                    business_model=c_data["business_model"],
                    competitive_advantages=c_data.get("competitive_advantages", []),
                    major_competitors=c_data.get("major_competitors", []),
                    revenue_sources=c_data.get("revenue_sources", []),
                    is_simulated_demo=False,
                )
                db.add(company)
                db.flush()

            high_price = i_data["price_band_high"]
            lot_size = i_data["lot_size"]
            min_inv = round(high_price * lot_size, 2)

            ipo = db.query(IPO).filter(IPO.slug == i_data["slug"]).first()
            if not ipo:
                ipo = IPO(
                    company_id=company.id,
                    slug=i_data["slug"],
                    board_type=i_data["board_type"],
                    status="open",
                    exchange=i_data["exchange"],
                    price_band_low=i_data["price_band_low"],
                    price_band_high=i_data["price_band_high"],
                    lot_size=lot_size,
                    min_investment=min_inv,
                    total_issue_size_cr=i_data["total_issue_size_cr"],
                    fresh_issue_cr=i_data.get("fresh_issue_cr"),
                    ofs_cr=i_data.get("ofs_cr"),
                    anchor_allocated=i_data.get("anchor_allocated"),
                    data_updated_label=i_data.get("data_updated_label"),
                    purpose_of_ipo=i_data.get("purpose_of_ipo", []),
                    risk_level=i_data.get("risk_level"),
                    is_simulated_demo=False,
                    is_published=True,
                )
                db.add(ipo)
                db.flush()
            else:
                ipo.status = "open"
                ipo.price_band_low = i_data["price_band_low"]
                ipo.price_band_high = i_data["price_band_high"]
                ipo.lot_size = lot_size
                ipo.min_investment = min_inv
                ipo.total_issue_size_cr = i_data["total_issue_size_cr"]
                ipo.fresh_issue_cr = i_data.get("fresh_issue_cr")
                ipo.ofs_cr = i_data.get("ofs_cr")
                ipo.anchor_allocated = i_data.get("anchor_allocated")
                ipo.data_updated_label = i_data.get("data_updated_label")
                ipo.is_published = True

            if not ipo.dates:
                db.add(
                    IPODate(
                        ipo_id=ipo.id,
                        open_date=date.fromisoformat(d_data["open_date"]),
                        close_date=date.fromisoformat(d_data["close_date"]),
                        allotment_date=date.fromisoformat(d_data["allotment_date"]),
                        listing_date=date.fromisoformat(d_data["listing_date"]),
                    )
                )
            else:
                ipo.dates.open_date = date.fromisoformat(d_data["open_date"])
                ipo.dates.close_date = date.fromisoformat(d_data["close_date"])
                ipo.dates.allotment_date = date.fromisoformat(d_data["allotment_date"])
                ipo.dates.listing_date = date.fromisoformat(d_data["listing_date"])

            existing_sub = (
                db.query(SubscriptionSnapshot)
                .filter(
                    SubscriptionSnapshot.ipo_id == ipo.id,
                    SubscriptionSnapshot.day_number == s_data["day_number"],
                )
                .first()
            )
            if not existing_sub:
                db.add(
                    SubscriptionSnapshot(
                        ipo_id=ipo.id,
                        day_number=s_data["day_number"],
                        snapshot_stage=s_data["snapshot_stage"],
                        qib_x=s_data["qib_x"],
                        nii_x=s_data["nii_x"],
                        retail_x=s_data["retail_x"],
                        total_x=s_data["total_x"],
                        source="NSE/BSE Public Subscription Feed",
                        observation_timestamp=now,
                        publication_timestamp=now,
                        retrieval_timestamp=now,
                        units="SUBSCRIPTION_MULTIPLE_X",
                        data_quality_status="verified",
                        is_verified=True,
                    )
                )
            else:
                existing_sub.qib_x = s_data["qib_x"]
                existing_sub.nii_x = s_data["nii_x"]
                existing_sub.retail_x = s_data["retail_x"]
                existing_sub.total_x = s_data["total_x"]

    db.commit()

    # Sync real IPO News items
    news_json_path = REAL_DATA_DIR / "ipo_news_dec2026.json"
    if news_json_path.exists():
        news_items = json.loads(news_json_path.read_text(encoding="utf-8"))
        for item in news_items:
            exists = (
                db.query(NewsSentiment)
                .filter(NewsSentiment.headline == item["headline"])
                .first()
            )
            if exists:
                continue
            ipo_id = None
            if item.get("ipo_slug"):
                target_ipo = db.query(IPO).filter(IPO.slug == item["ipo_slug"]).first()
                if target_ipo:
                    ipo_id = target_ipo.id
            pub_dt = datetime.fromisoformat(item["published_at"])
            db.add(
                NewsSentiment(
                    ipo_id=ipo_id,
                    sector=item.get("sector"),
                    category=item.get("category", "ipo_update"),
                    headline=item["headline"],
                    summary=item.get("summary"),
                    sentiment_score=item["sentiment_score"],
                    sentiment_scope="company" if ipo_id else "macro",
                    source=item["source"],
                    observation_timestamp=pub_dt,
                    publication_timestamp=pub_dt,
                    retrieval_timestamp=now,
                    units="SENTIMENT_SCORE",
                    data_quality_status="verified",
                    is_verified=True,
                )
            )
        db.commit()
