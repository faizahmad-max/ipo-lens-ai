from __future__ import annotations

from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_optional_user
from app.core.compliance import COMPLIANCE_STATE
from app.db.models import HistoricalListing, IPO, MarketSnapshot, NewsSentiment, User
from app.db.session import get_db
from app.schemas.ipo import DashboardSummaryOut, IPODetailOut, IPOListItemOut
from app.services.live_sync_service import compute_data_freshness_status
from app.services.prediction_service import generate_ipo_prediction

router = APIRouter(prefix="/ipos", tags=["IPOs & Dashboard"])


def _latest_sub(ipo: IPO):
    if not ipo.subscription_snapshots:
        return None
    return sorted(ipo.subscription_snapshots, key=lambda s: s.day_number)[-1]


def _serialize_ipo_list_item(
    ipo: IPO,
    latest_market: Optional[MarketSnapshot],
    user_role: str,
    include_prob: bool = False,
) -> IPOListItemOut:
    sub = _latest_sub(ipo)
    hist = ipo.historical_listing
    prob_pos = None
    locked = COMPLIANCE_STATE.private_research_mode and not COMPLIANCE_STATE.public_forecasting_enabled and not ipo.is_simulated_demo and user_role not in {"admin", "researcher", "analyst"}

    if include_prob and not locked:
        pred = generate_ipo_prediction(ipo, latest_market, None, forecast_stage="after_close", user_role=user_role)
        prob_pos = pred.get("prob_positive")

    return IPOListItemOut(
        id=ipo.id,
        slug=ipo.slug,
        company_name=ipo.company.name if ipo.company else ipo.slug,
        logo_url=ipo.company.logo_url if ipo.company else None,
        industry=ipo.company.industry if ipo.company else "",
        sector=ipo.company.sector if ipo.company else "",
        board_type=ipo.board_type,
        status=ipo.status,
        exchange=ipo.exchange,
        open_date=ipo.dates.open_date if ipo.dates else None,
        close_date=ipo.dates.close_date if ipo.dates else None,
        allotment_date=ipo.dates.allotment_date if ipo.dates else None,
        listing_date=ipo.dates.listing_date if ipo.dates else None,
        price_band_low=ipo.price_band_low,
        price_band_high=ipo.price_band_high,
        final_issue_price=ipo.final_issue_price,
        lot_size=ipo.lot_size,
        min_investment=ipo.min_investment,
        total_issue_size_cr=ipo.total_issue_size_cr,
        anchor_allocated=ipo.anchor_allocated,
        data_updated_label=ipo.data_updated_label,
        source_provider=ipo.source_provider,
        last_synced_at=ipo.last_synced_at,
        data_freshness_status=(
            "fresh"
            if ipo.is_simulated_demo
            else compute_data_freshness_status(
                ipo.last_synced_at or (sub.observation_timestamp if sub else None),
                max_fresh_minutes=1440,
            )
        ),
        qib_x=sub.qib_x if sub else None,
        nii_x=sub.nii_x if sub else None,
        retail_x=sub.retail_x if sub else None,
        total_x=sub.total_x if sub else None,
        financial_strength_score=ipo.financial_strength_score,
        valuation_indicator=ipo.valuation_indicator,
        risk_level=ipo.risk_level,
        research_prob_positive=prob_pos,
        research_mode_locked=locked,
        is_simulated_demo=ipo.is_simulated_demo,
        listing_open_return_pct=hist.listing_open_return_pct if hist else None,
    )


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryOut:
    ipos_q = db.query(IPO).options(joinedload(IPO.dates))
    if not COMPLIANCE_STATE.demo_mode:
        ipos_q = ipos_q.filter(IPO.is_simulated_demo.is_(False), IPO.is_published.is_(True))
    ipos = ipos_q.all()

    today = date.today()
    week_end = today + timedelta(days=7)

    upcoming = sum(1 for i in ipos if i.status == "upcoming")
    open_cnt = sum(1 for i in ipos if i.status == "open")
    listing_week = sum(
        1
        for i in ipos
        if i.dates and i.dates.listing_date and today <= i.dates.listing_date <= week_end
    )

    hist_q = db.query(HistoricalListing)
    if not COMPLIANCE_STATE.demo_mode:
        hist_q = hist_q.filter(HistoricalListing.data_quality_status == "verified")
    hist_rows = hist_q.all()

    if hist_rows:
        avg_gain = round(sum(h.listing_open_return_pct for h in hist_rows) / len(hist_rows), 2)
        pos_rate = round(sum(1 for h in hist_rows if h.outcome_class == "positive") / len(hist_rows) * 100.0, 1)
    else:
        avg_gain = None
        pos_rate = None

    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()

    return DashboardSummaryOut(
        total_upcoming_ipos=upcoming,
        currently_open_ipos=open_cnt,
        listing_this_week=listing_week,
        avg_historical_listing_gain_pct=avg_gain,
        historical_positive_listing_rate_pct=pos_rate,
        market_sentiment=latest_mkt.sentiment_label if latest_mkt else "unavailable",
        nifty_50_close=latest_mkt.nifty_50_close if latest_mkt else None,
        nifty_30d_return_pct=latest_mkt.nifty_30d_return_pct if latest_mkt else None,
        india_vix=latest_mkt.india_vix if latest_mkt else None,
        data_mode="simulated_demo" if COMPLIANCE_STATE.demo_mode else "live_research",
        sample_size_historical=len(hist_rows),
    )


def _query_ipos_list(
    db: Session,
    user: Optional[User],
    status: Optional[str] = None,
    board_type: Optional[str] = None,
    sector: Optional[str] = None,
    search: Optional[str] = None,
    include_bulk_history: bool = False,
    include_probabilities: bool = True,
    limit: int = 50,
) -> List[IPOListItemOut]:
    q = (
        db.query(IPO)
        .options(
            joinedload(IPO.company),
            joinedload(IPO.dates),
            joinedload(IPO.subscription_snapshots),
            joinedload(IPO.historical_listing),
        )
    )
    if not COMPLIANCE_STATE.demo_mode:
        q = q.filter(IPO.is_simulated_demo.is_(False), IPO.is_published.is_(True))
    if status:
        q = q.filter(IPO.status == status)
    if board_type:
        q = q.filter(IPO.board_type == board_type)
    if not include_bulk_history:
        q = q.filter(~IPO.slug.like("sim-hist-%"))

    items = q.limit(limit).all()
    if sector:
        items = [i for i in items if i.company and i.company.sector.lower() == sector.lower()]
    if search:
        s_low = search.lower()
        items = [
            i
            for i in items
            if (i.company and (s_low in i.company.name.lower() or s_low in i.company.industry.lower()))
            or s_low in i.slug.lower()
        ]

    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    role = user.role if user else "anonymous"
    return [_serialize_ipo_list_item(i, latest_mkt, role, include_prob=include_probabilities) for i in items]


@router.get("", response_model=List[IPOListItemOut])
def list_ipos(
    status: Optional[str] = Query(default=None),
    board_type: Optional[str] = Query(default=None),
    sector: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    include_bulk_history: bool = Query(default=False),
    include_probabilities: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=300),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
) -> List[IPOListItemOut]:
    return _query_ipos_list(
        db=db,
        user=user,
        status=status,
        board_type=board_type,
        sector=sector,
        search=search,
        include_bulk_history=include_bulk_history,
        include_probabilities=include_probabilities,
        limit=limit,
    )


@router.get("/upcoming", response_model=List[IPOListItemOut])
def list_upcoming_ipos(db: Session = Depends(get_db), user: Optional[User] = Depends(get_optional_user)) -> List[IPOListItemOut]:
    return _query_ipos_list(db=db, user=user, status="upcoming")


@router.get("/open", response_model=List[IPOListItemOut])
def list_open_ipos(db: Session = Depends(get_db), user: Optional[User] = Depends(get_optional_user)) -> List[IPOListItemOut]:
    return _query_ipos_list(db=db, user=user, status="open")


@router.get("/closed", response_model=List[IPOListItemOut])
def list_closed_ipos(db: Session = Depends(get_db), user: Optional[User] = Depends(get_optional_user)) -> List[IPOListItemOut]:
    return _query_ipos_list(db=db, user=user, status="closed")


@router.get("/listed", response_model=List[IPOListItemOut])
def list_listed_ipos(db: Session = Depends(get_db), user: Optional[User] = Depends(get_optional_user)) -> List[IPOListItemOut]:
    return _query_ipos_list(db=db, user=user, status="listed")


@router.get("/compare", response_model=List[IPODetailOut])
def compare_ipos(
    slugs: str = Query(..., description="Comma-separated up to 4 IPO slugs"),
    db: Session = Depends(get_db),
) -> List[IPODetailOut]:
    slug_list = [s.strip() for s in slugs.split(",") if s.strip()][:4]
    if not slug_list:
        raise HTTPException(status_code=400, detail="Provide 1 to 4 IPO slugs.")
    results = []
    for s in slug_list:
        detail = get_ipo_detail(s, db)
        results.append(detail)
    return results


@router.get("/export/csv")
def export_permitted_csv(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    """Export permitted factual IPO summary data as CSV (zero GMP, zero private forecasts)."""
    q = db.query(IPO).options(joinedload(IPO.company), joinedload(IPO.dates), joinedload(IPO.historical_listing))
    if not COMPLIANCE_STATE.demo_mode:
        q = q.filter(IPO.is_simulated_demo.is_(False), IPO.is_published.is_(True))
    if status:
        q = q.filter(IPO.status == status)
    items = q.filter(~IPO.slug.like("sim-hist-%")).all()

    lines = ["slug,company_name,industry,board_type,status,price_band_low,price_band_high,lot_size,issue_size_cr,listing_open_return_pct,data_mode"]
    for i in items:
        ret = i.historical_listing.listing_open_return_pct if i.historical_listing else ""
        mode = "simulated_demo" if i.is_simulated_demo else "verified"
        cname = (i.company.name if i.company else i.slug).replace(",", " ")
        ind = (i.company.industry if i.company else "").replace(",", " ")
        lines.append(
            f"{i.slug},{cname},{ind},{i.board_type},{i.status},{i.price_band_low or ''},{i.price_band_high or ''},{i.lot_size or ''},{i.total_issue_size_cr or ''},{ret},{mode}"
        )
    return PlainTextResponse("\n".join(lines), media_type="text/csv")


@router.get("/{slug}", response_model=IPODetailOut)
def get_ipo_detail(slug: str, db: Session = Depends(get_db)) -> IPODetailOut:
    ipo = (
        db.query(IPO)
        .options(
            joinedload(IPO.company),
            joinedload(IPO.dates),
            joinedload(IPO.financial_statements),
            joinedload(IPO.financial_ratios),
            joinedload(IPO.subscription_snapshots),
            joinedload(IPO.risk_factors),
            joinedload(IPO.historical_listing),
        )
        .filter(IPO.slug == slug)
        .first()
    )
    if not ipo:
        raise HTTPException(status_code=404, detail=f"IPO '{slug}' not found.")
    if ipo.is_simulated_demo and not COMPLIANCE_STATE.demo_mode:
        raise HTTPException(status_code=404, detail="Demo IPO unavailable when DEMO_MODE=false.")

    return IPODetailOut(
        id=ipo.id,
        slug=ipo.slug,
        symbol_nse=ipo.symbol_nse,
        symbol_bse=ipo.symbol_bse,
        board_type=ipo.board_type,
        status=ipo.status,
        exchange=ipo.exchange,
        price_band_low=ipo.price_band_low,
        price_band_high=ipo.price_band_high,
        final_issue_price=ipo.final_issue_price,
        face_value=ipo.face_value,
        lot_size=ipo.lot_size,
        min_investment=ipo.min_investment,
        total_issue_size_cr=ipo.total_issue_size_cr,
        fresh_issue_cr=ipo.fresh_issue_cr,
        ofs_cr=ipo.ofs_cr,
        promoter_holding_pre_pct=ipo.promoter_holding_pre_pct,
        promoter_holding_post_pct=ipo.promoter_holding_post_pct,
        registrar=ipo.registrar,
        lead_managers=ipo.lead_managers,
        purpose_of_ipo=ipo.purpose_of_ipo,
        rhp_url=ipo.rhp_url,
        qib_reservation_pct=ipo.qib_reservation_pct,
        nii_reservation_pct=ipo.nii_reservation_pct,
        retail_reservation_pct=ipo.retail_reservation_pct,
        anchor_allocated=ipo.anchor_allocated,
        data_updated_label=ipo.data_updated_label,
        financial_strength_score=ipo.financial_strength_score,
        valuation_indicator=ipo.valuation_indicator,
        risk_level=ipo.risk_level,
        is_simulated_demo=ipo.is_simulated_demo,
        is_published=ipo.is_published,
        company=ipo.company,
        dates=ipo.dates,
        financial_statements=sorted(ipo.financial_statements, key=lambda x: x.fiscal_year),
        financial_ratios=sorted(ipo.financial_ratios, key=lambda x: x.fiscal_year),
        subscription_snapshots=sorted(ipo.subscription_snapshots, key=lambda x: x.day_number),
        risk_factors=ipo.risk_factors,
        historical_listing=ipo.historical_listing,
    )
