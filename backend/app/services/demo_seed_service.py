from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models import (
    Company,
    DataSource,
    FinancialRatio,
    FinancialStatement,
    HistoricalListing,
    IPO,
    IPODate,
    MarketSnapshot,
    RiskFactor,
    SubscriptionSnapshot,
    User,
    UserSubscription,
)
from app.services.ingestion_service import compute_listing_return, ingest_historical_csv

ROOT_DIR = Path(__file__).resolve().parents[3]
SAMPLE_DIR = ROOT_DIR / "data" / "sample"


def seed_demo_environment(db: Session) -> None:
    """Seed clearly labeled simulated data ONLY when DEMO_MODE=true.

    In production (DEMO_MODE=false), this function performs zero seeding of
    financial values so no fabricated or hardcoded numbers ever appear.
    """
    settings = get_settings()
    if not settings.DEMO_MODE:
        return

    # 1. Seed default data sources metadata
    if db.query(DataSource).count() == 0:
        db.add_all([
            DataSource(
                name="NSE India Official Feed (Configured Adapter)",
                source_type="exchange",
                base_url="https://www.nseindia.com",
                license_notes="Authorized exchange subscription & listing price attribution required.",
                rate_limit_rpm=20,
                is_enabled=True,
                last_status="demo_standby",
            ),
            DataSource(
                name="BSE India Official Feed (Configured Adapter)",
                source_type="exchange",
                base_url="https://www.bseindia.com",
                license_notes="Used for BSE-exclusive & BSE SME listings.",
                rate_limit_rpm=20,
                is_enabled=True,
                last_status="demo_standby",
            ),
            DataSource(
                name="SEBI Public RHP Filings",
                source_type="regulator",
                base_url="https://www.sebi.gov.in",
                license_notes="Public DRHP/RHP PDF retrieval respecting rate limits.",
                rate_limit_rpm=10,
                is_enabled=True,
                last_status="demo_standby",
            ),
        ])
        db.commit()

    # 2. Seed demo users (standard user + admin) if missing
    if not db.query(User).filter(User.email == "demo@ipolens.ai").first():
        demo_user = User(
            email="demo@ipolens.ai",
            full_name="Aarav Mehta (Demo Researcher)",
            hashed_password=hash_password("DemoPass#2026"),
            auth_provider="email",
            role="researcher",
            preferred_language="en",
            is_email_verified=True,
        )
        db.add(demo_user)
        db.flush()
        db.add(UserSubscription(user_id=demo_user.id, plan_code="free", status="active", is_test_mode=True))

    if not db.query(User).filter(User.email == "admin@ipolens.ai").first():
        admin_user = User(
            email="admin@ipolens.ai",
            full_name="Compliance Admin",
            hashed_password=hash_password("AdminPass#2026"),
            auth_provider="email",
            role="admin",
            preferred_language="en",
            is_email_verified=True,
        )
        db.add(admin_user)
        db.flush()
        db.add(UserSubscription(user_id=admin_user.id, plan_code="premium", status="active", is_test_mode=True))

    db.commit()

    # 3. Seed current MarketSnapshot for dashboard KPIs
    if db.query(MarketSnapshot).count() == 0:
        db.add(
            MarketSnapshot(
                snapshot_date=date.today(),
                nifty_50_close=24385.40,
                nifty_5d_return_pct=0.84,
                nifty_10d_return_pct=1.62,
                nifty_30d_return_pct=3.18,
                india_vix=14.12,
                market_breadth_adv_dec=1.34,
                recent_ipo_avg_gain_pct=18.4,
                sentiment_label="constructive",
                source="Simulated Demo Market Benchmark",
                observation_timestamp=datetime.now(timezone.utc),
                retrieval_timestamp=datetime.now(timezone.utc),
                units="INDEX_PTS_AND_PCT",
                data_quality_status="simulated_demo",
                is_verified=False,
            )
        )
        db.commit()

    # 4. Ingest historical simulated CSV if not yet loaded
    hist_csv_path = SAMPLE_DIR / "historical_ipos_sample.csv"
    if hist_csv_path.exists() and db.query(HistoricalListing).count() < 100:
        ingest_historical_csv(db, hist_csv_path.read_text(encoding="utf-8"), auto_verify=False)

    # 5. Load rich demo IPOs JSON
    demo_json_path = SAMPLE_DIR / "demo_ipos.json"
    if not demo_json_path.exists():
        return

    items = json.loads(demo_json_path.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    prov = dict(
        source="IPO Lens AI Simulated Demo Dataset",
        observation_timestamp=now,
        publication_timestamp=now,
        retrieval_timestamp=now,
        units="INR_CR",
        data_quality_status="simulated_demo",
        is_verified=False,
    )

    for entry in items:
        comp_data = entry["company"]
        ipo_data = entry["ipo"]
        if db.query(IPO).filter(IPO.slug == ipo_data["slug"]).first():
            continue

        company = Company(
            name=comp_data["name"],
            slug=comp_data["slug"],
            logo_url=f"https://api.dicebear.com/9.x/initials/svg?seed={comp_data['slug']}",
            industry=comp_data["industry"],
            sector=comp_data["sector"],
            incorporation_date=date.fromisoformat(comp_data["incorporation_date"]),
            promoters=comp_data["promoters"],
            business_description=comp_data["business_description"],
            business_model=comp_data["business_model"],
            competitive_advantages=comp_data["competitive_advantages"],
            major_competitors=comp_data["major_competitors"],
            revenue_sources=comp_data["revenue_sources"],
            headquarters=comp_data.get("headquarters"),
            is_simulated_demo=True,
        )
        db.add(company)
        db.flush()

        high_price = ipo_data.get("final_issue_price") or ipo_data.get("price_band_high") or 100.0
        lot_size = ipo_data.get("lot_size") or 1
        min_inv = round(high_price * lot_size, 2)

        ipo = IPO(
            company_id=company.id,
            slug=ipo_data["slug"],
            symbol_nse=ipo_data.get("symbol_nse"),
            symbol_bse=ipo_data.get("symbol_bse"),
            board_type=ipo_data["board_type"],
            status=ipo_data["status"],
            exchange=ipo_data["exchange"],
            price_band_low=ipo_data.get("price_band_low"),
            price_band_high=ipo_data.get("price_band_high"),
            final_issue_price=ipo_data.get("final_issue_price"),
            face_value=ipo_data.get("face_value"),
            lot_size=lot_size,
            min_investment=min_inv,
            total_issue_size_cr=ipo_data.get("total_issue_size_cr"),
            fresh_issue_cr=ipo_data.get("fresh_issue_cr"),
            ofs_cr=ipo_data.get("ofs_cr"),
            promoter_holding_pre_pct=ipo_data.get("promoter_holding_pre_pct"),
            promoter_holding_post_pct=ipo_data.get("promoter_holding_post_pct"),
            registrar=ipo_data.get("registrar"),
            lead_managers=ipo_data.get("lead_managers", []),
            purpose_of_ipo=ipo_data.get("purpose_of_ipo", []),
            rhp_url=f"/rhp-analyzer?ipo={ipo_data['slug']}",
            financial_strength_score=ipo_data.get("financial_strength_score"),
            valuation_indicator=ipo_data.get("valuation_indicator"),
            risk_level=ipo_data.get("risk_level"),
            is_simulated_demo=True,
            is_published=True,
        )
        db.add(ipo)
        db.flush()

        d = entry["dates"]
        db.add(
            IPODate(
                ipo_id=ipo.id,
                open_date=date.fromisoformat(d["open_date"]),
                close_date=date.fromisoformat(d["close_date"]),
                allotment_date=date.fromisoformat(d["allotment_date"]),
                listing_date=date.fromisoformat(d["listing_date"]),
            )
        )

        for fin in entry["financials"]:
            db.add(FinancialStatement(ipo_id=ipo.id, **fin, **prov))

        ratio = entry["ratios"]
        db.add(FinancialRatio(ipo_id=ipo.id, **ratio, **prov))

        for sub in entry["subscriptions"]:
            db.add(
                SubscriptionSnapshot(
                    ipo_id=ipo.id,
                    day_number=sub["day_number"],
                    snapshot_stage=sub["snapshot_stage"],
                    qib_x=sub["qib_x"],
                    nii_x=sub["nii_x"],
                    retail_x=sub["retail_x"],
                    employee_x=sub.get("employee_x"),
                    total_x=sub["total_x"],
                    retail_applications_count=sub.get("retail_applications_count"),
                    source="Simulated Demo Subscription Feed",
                    observation_timestamp=now - timedelta(days=max(0, 3 - sub["day_number"])),
                    publication_timestamp=now,
                    retrieval_timestamp=now,
                    units="SUBSCRIPTION_MULTIPLE_X",
                    data_quality_status="simulated_demo",
                    is_verified=False,
                )
            )

        for rf in entry["risks"]:
            db.add(RiskFactor(ipo_id=ipo.id, **rf, **prov))

        if "listing_outcome" in entry and ipo.final_issue_price:
            lo = entry["listing_outcome"]
            open_ret, outcome_cls = compute_listing_return(ipo.final_issue_price, lo["listing_open_price"])
            close_ret, _ = compute_listing_return(ipo.final_issue_price, lo["listing_close_price"])
            db.add(
                HistoricalListing(
                    ipo_id=ipo.id,
                    exchange_selected="NSE" if ipo.board_type == "mainboard" else "BSE",
                    listing_date=date.fromisoformat(d["listing_date"]),
                    issue_price=ipo.final_issue_price,
                    listing_open_price=lo["listing_open_price"],
                    listing_close_price=lo["listing_close_price"],
                    listing_open_return_pct=open_ret,
                    listing_close_return_pct=close_ret,
                    outcome_class=outcome_cls,
                    **prov,
                )
            )

    db.commit()
