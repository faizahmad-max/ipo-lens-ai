from __future__ import annotations

import csv
import io
import json
import math
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.db.models import (
    Company,
    DataQualityReport,
    FinancialRatio,
    FinancialStatement,
    HistoricalListing,
    IPO,
    IPODate,
    MarketSnapshot,
    NewsSentiment,
    SubscriptionSnapshot,
)

REQUIRED_CSV_COLUMNS = {
    "company_name",
    "slug",
    "industry",
    "sector",
    "board_type",
    "exchange_selected",
    "listing_date",
    "issue_price",
    "listing_open_price",
    "total_issue_size_cr",
    "source",
    "observation_timestamp",
    "units",
    "data_quality_status",
}

ALLOWED_BOARD_TYPES = {"mainboard", "sme"}
ALLOWED_EXCHANGES = {"NSE", "BSE"}
ALLOWED_QUALITY_STATUSES = {"verified", "provisional", "simulated_demo", "flagged"}


def _parse_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip()
    if s == "" or s.lower() in {"na", "n/a", "null", "none", "nan"}:
        return None
    num = float(s)
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _parse_date(val: Any) -> Optional[date]:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    return date.fromisoformat(s[:10])


def _parse_datetime(val: Any, fallback: Optional[datetime] = None) -> datetime:
    if val is None or str(val).strip() == "":
        return fallback or datetime.now(timezone.utc)
    s = str(val).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def compute_listing_return(issue_price: float, listing_price: float) -> Tuple[float, str]:
    """Canonical target computation with zero-tolerance flat classification."""
    if issue_price <= 0:
        raise ValueError("issue_price must be strictly positive")
    ret_pct = ((listing_price - issue_price) / issue_price) * 100.0
    if abs(ret_pct) < 0.05:
        outcome_class = "flat"
    elif ret_pct > 0:
        outcome_class = "positive"
    else:
        outcome_class = "negative"
    return round(ret_pct, 4), outcome_class


def validate_csv_row(row: Dict[str, str], row_num: int) -> Tuple[Optional[Dict[str, Any]], List[str], List[str]]:
    """Validate and normalize one historical IPO CSV row, catching leakage or impossible values."""
    errors: List[str] = []
    warnings: List[str] = []

    missing_req = [col for col in REQUIRED_CSV_COLUMNS if not str(row.get(col, "")).strip()]
    if missing_req:
        errors.append(f"Row {row_num}: missing required columns {missing_req}")
        return None, warnings, errors

    board_type = row["board_type"].strip().lower()
    if board_type not in ALLOWED_BOARD_TYPES:
        errors.append(f"Row {row_num}: invalid board_type '{board_type}'")

    exchange_selected = row["exchange_selected"].strip().upper()
    if exchange_selected not in ALLOWED_EXCHANGES:
        errors.append(f"Row {row_num}: invalid exchange_selected '{exchange_selected}'")

    quality_status = row["data_quality_status"].strip().lower()
    if quality_status not in ALLOWED_QUALITY_STATUSES:
        errors.append(f"Row {row_num}: invalid data_quality_status '{quality_status}'")

    try:
        listing_dt = _parse_date(row["listing_date"])
        open_dt = _parse_date(row.get("open_date"))
        close_dt = _parse_date(row.get("close_date"))
        issue_price = _parse_float(row["issue_price"])
        listing_open_price = _parse_float(row["listing_open_price"])
        listing_close_price = _parse_float(row.get("listing_close_price"))
        total_issue_size_cr = _parse_float(row["total_issue_size_cr"])
    except (ValueError, TypeError) as exc:
        errors.append(f"Row {row_num}: parse error ({exc})")
        return None, warnings, errors

    if listing_dt is None:
        errors.append(f"Row {row_num}: invalid listing_date")
    if issue_price is None or issue_price <= 0:
        errors.append(f"Row {row_num}: issue_price must be > 0")
    if listing_open_price is None or listing_open_price <= 0:
        errors.append(f"Row {row_num}: listing_open_price must be > 0")
    if total_issue_size_cr is None or total_issue_size_cr <= 0:
        errors.append(f"Row {row_num}: total_issue_size_cr must be > 0")

    # Chronological sanity check (prevent reversed dates / leakage)
    if open_dt and close_dt and close_dt < open_dt:
        errors.append(f"Row {row_num}: close_date ({close_dt}) precedes open_date ({open_dt})")
    if close_dt and listing_dt and listing_dt < close_dt:
        errors.append(f"Row {row_num}: listing_date ({listing_dt}) precedes close_date ({close_dt})")

    # Reject GMP columns if accidentally included
    for key in row.keys():
        if "gmp" in key.lower() or "grey_market" in key.lower():
            errors.append(f"Row {row_num}: prohibited GMP column '{key}' detected")

    if errors:
        return None, warnings, errors

    obs_ts = _parse_datetime(row.get("observation_timestamp"))
    pub_ts = _parse_datetime(row.get("publication_timestamp"), fallback=obs_ts)
    fresh_cr = _parse_float(row.get("fresh_issue_cr"))
    ofs_cr = _parse_float(row.get("ofs_cr"))

    if fresh_cr is not None and ofs_cr is not None:
        if abs((fresh_cr + ofs_cr) - total_issue_size_cr) > max(1.0, total_issue_size_cr * 0.05):
            warnings.append(
                f"Row {row_num} ({row['slug']}): fresh_issue_cr + ofs_cr differs from total_issue_size_cr by >5%"
            )

    ipo_pe = _parse_float(row.get("ipo_pe_ratio"))
    if ipo_pe is not None and ipo_pe <= 0:
        warnings.append(f"Row {row_num} ({row['slug']}): non-positive P/E normalized to null (loss-making)")
        ipo_pe = None

    open_ret_pct, outcome_class = compute_listing_return(issue_price, listing_open_price)
    close_ret_pct = None
    if listing_close_price and listing_close_price > 0:
        close_ret_pct, _ = compute_listing_return(issue_price, listing_close_price)

    normalized = {
        "company_name": row["company_name"].strip(),
        "slug": row["slug"].strip().lower(),
        "industry": row["industry"].strip(),
        "sector": row["sector"].strip(),
        "board_type": board_type,
        "exchange_selected": exchange_selected,
        "listing_date": listing_dt,
        "open_date": open_dt,
        "close_date": close_dt,
        "issue_price": issue_price,
        "listing_open_price": listing_open_price,
        "listing_close_price": listing_close_price,
        "listing_open_return_pct": open_ret_pct,
        "listing_close_return_pct": close_ret_pct,
        "return_5d_pct": _parse_float(row.get("return_5d_pct")),
        "return_30d_pct": _parse_float(row.get("return_30d_pct")),
        "return_90d_pct": _parse_float(row.get("return_90d_pct")),
        "outcome_class": outcome_class,
        "total_issue_size_cr": total_issue_size_cr,
        "fresh_issue_cr": fresh_cr,
        "ofs_cr": ofs_cr,
        "promoter_holding_pre_pct": _parse_float(row.get("promoter_holding_pre_pct")),
        "promoter_holding_post_pct": _parse_float(row.get("promoter_holding_post_pct")),
        "revenue_cagr_3y_pct": _parse_float(row.get("revenue_cagr_3y_pct")),
        "pat_growth_pct": _parse_float(row.get("pat_growth_pct")),
        "ebitda_margin_pct": _parse_float(row.get("ebitda_margin_pct")),
        "debt_to_equity": _parse_float(row.get("debt_to_equity")),
        "roe_pct": _parse_float(row.get("roe_pct")),
        "roce_pct": _parse_float(row.get("roce_pct")),
        "ocf_to_pat_ratio": _parse_float(row.get("ocf_to_pat_ratio")),
        "ipo_pe_ratio": ipo_pe,
        "peer_median_pe": _parse_float(row.get("peer_median_pe")),
        "pb_ratio": _parse_float(row.get("pb_ratio")),
        "ev_ebitda": _parse_float(row.get("ev_ebitda")),
        "qib_day1_x": _parse_float(row.get("qib_day1_x")),
        "qib_day2_x": _parse_float(row.get("qib_day2_x")),
        "qib_final_x": _parse_float(row.get("qib_final_x")) or 0.0,
        "nii_final_x": _parse_float(row.get("nii_final_x")) or 0.0,
        "retail_final_x": _parse_float(row.get("retail_final_x")) or 0.0,
        "nifty_5d_return_pct": _parse_float(row.get("nifty_5d_return_pct")),
        "nifty_10d_return_pct": _parse_float(row.get("nifty_10d_return_pct")),
        "nifty_30d_return_pct": _parse_float(row.get("nifty_30d_return_pct")),
        "india_vix": _parse_float(row.get("india_vix")),
        "market_breadth_adv_dec": _parse_float(row.get("market_breadth_adv_dec")),
        "recent_ipo_avg_gain_pct": _parse_float(row.get("recent_ipo_avg_gain_pct")),
        "news_sentiment_score": _parse_float(row.get("news_sentiment_score")),
        "source": row["source"].strip(),
        "observation_timestamp": obs_ts,
        "publication_timestamp": pub_ts,
        "retrieval_timestamp": datetime.now(timezone.utc),
        "units": row["units"].strip(),
        "data_quality_status": quality_status,
        "is_simulated_demo": quality_status == "simulated_demo",
    }
    return normalized, warnings, errors


def ingest_historical_csv(
    db: Session,
    csv_text: str,
    actor_user_id: Optional[str] = None,
    auto_verify: bool = False,
) -> Dict[str, Any]:
    """Parse, validate, and upsert historical IPO records with full provenance tracking."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return {
            "total_rows": 0,
            "inserted_ipos": 0,
            "updated_ipos": 0,
            "rejected_rows": 0,
            "warnings": [],
            "errors": ["Empty CSV or missing header row."],
        }

    total_rows = 0
    inserted = 0
    updated = 0
    rejected = 0
    all_warnings: List[str] = []
    all_errors: List[str] = []

    for idx, raw_row in enumerate(reader, start=2):
        total_rows += 1
        data, warnings, errors = validate_csv_row(raw_row, idx)
        all_warnings.extend(warnings)
        if errors or data is None:
            rejected += 1
            all_errors.extend(errors)
            continue

        company = db.query(Company).filter(Company.slug == data["slug"]).first()
        if not company:
            company = Company(
                name=data["company_name"],
                slug=data["slug"],
                industry=data["industry"],
                sector=data["sector"],
                is_simulated_demo=data["is_simulated_demo"],
            )
            db.add(company)
            db.flush()

        ipo = db.query(IPO).filter(IPO.slug == data["slug"]).first()
        is_new = ipo is None
        if not ipo:
            ipo = IPO(
                company_id=company.id,
                slug=data["slug"],
                board_type=data["board_type"],
                status="listed",
                exchange=data["exchange_selected"],
                final_issue_price=data["issue_price"],
                price_band_high=data["issue_price"],
                total_issue_size_cr=data["total_issue_size_cr"],
                fresh_issue_cr=data["fresh_issue_cr"],
                ofs_cr=data["ofs_cr"],
                promoter_holding_pre_pct=data["promoter_holding_pre_pct"],
                promoter_holding_post_pct=data["promoter_holding_post_pct"],
                is_simulated_demo=data["is_simulated_demo"],
                is_published=auto_verify or data["data_quality_status"] in {"verified", "simulated_demo"},
            )
            db.add(ipo)
            db.flush()
            inserted += 1
        else:
            ipo.final_issue_price = data["issue_price"]
            ipo.total_issue_size_cr = data["total_issue_size_cr"]
            ipo.fresh_issue_cr = data["fresh_issue_cr"]
            ipo.ofs_cr = data["ofs_cr"]
            ipo.status = "listed"
            updated += 1

        if not ipo.dates:
            db.add(
                IPODate(
                    ipo_id=ipo.id,
                    open_date=data["open_date"],
                    close_date=data["close_date"],
                    listing_date=data["listing_date"],
                )
            )
        else:
            ipo.dates.open_date = data["open_date"] or ipo.dates.open_date
            ipo.dates.close_date = data["close_date"] or ipo.dates.close_date
            ipo.dates.listing_date = data["listing_date"]

        prov_kwargs = dict(
            source=data["source"],
            observation_timestamp=data["observation_timestamp"],
            publication_timestamp=data["publication_timestamp"],
            retrieval_timestamp=data["retrieval_timestamp"],
            units=data["units"],
            data_quality_status=data["data_quality_status"],
            is_verified=auto_verify or data["data_quality_status"] == "verified",
        )

        if not ipo.historical_listing:
            db.add(
                HistoricalListing(
                    ipo_id=ipo.id,
                    exchange_selected=data["exchange_selected"],
                    listing_date=data["listing_date"],
                    issue_price=data["issue_price"],
                    listing_open_price=data["listing_open_price"],
                    listing_close_price=data["listing_close_price"],
                    listing_open_return_pct=data["listing_open_return_pct"],
                    listing_close_return_pct=data["listing_close_return_pct"],
                    return_5d_pct=data.get("return_5d_pct"),
                    return_30d_pct=data.get("return_30d_pct"),
                    return_90d_pct=data.get("return_90d_pct"),
                    outcome_class=data["outcome_class"],
                    **prov_kwargs,
                )
            )

        if is_new:
            db.add(
                FinancialRatio(
                    ipo_id=ipo.id,
                    fiscal_year="IPO_LATEST",
                    debt_to_equity=data["debt_to_equity"],
                    roe_pct=data["roe_pct"],
                    roce_pct=data["roce_pct"],
                    pe_ratio=data["ipo_pe_ratio"],
                    peer_median_pe=data["peer_median_pe"],
                    pb_ratio=data["pb_ratio"],
                    ev_ebitda=data["ev_ebitda"],
                    ocf_to_pat_ratio=data["ocf_to_pat_ratio"],
                    revenue_cagr_3y_pct=data["revenue_cagr_3y_pct"],
                    pat_cagr_3y_pct=data["pat_growth_pct"],
                    **prov_kwargs,
                )
            )
            db.add(
                FinancialStatement(
                    ipo_id=ipo.id,
                    fiscal_year="IPO_LATEST",
                    revenue_growth_pct=data["revenue_cagr_3y_pct"],
                    ebitda_margin_pct=data["ebitda_margin_pct"],
                    **prov_kwargs,
                )
            )
            total_x = round(
                (data["qib_final_x"] * 0.50) + (data["nii_final_x"] * 0.15) + (data["retail_final_x"] * 0.35),
                2,
            )
            db.add(
                SubscriptionSnapshot(
                    ipo_id=ipo.id,
                    day_number=3,
                    snapshot_stage="after_close",
                    qib_x=data["qib_final_x"],
                    nii_x=data["nii_final_x"],
                    retail_x=data["retail_final_x"],
                    total_x=total_x,
                    **prov_kwargs,
                )
            )
            if data["nifty_30d_return_pct"] is not None or data["india_vix"] is not None:
                db.add(
                    MarketSnapshot(
                        snapshot_date=data["listing_date"],
                        nifty_5d_return_pct=data["nifty_5d_return_pct"],
                        nifty_10d_return_pct=data["nifty_10d_return_pct"],
                        nifty_30d_return_pct=data["nifty_30d_return_pct"],
                        india_vix=data["india_vix"],
                        market_breadth_adv_dec=data["market_breadth_adv_dec"],
                        recent_ipo_avg_gain_pct=data["recent_ipo_avg_gain_pct"],
                        sentiment_label="risk_on" if (data["nifty_30d_return_pct"] or 0) > 1.5 else "neutral",
                        **prov_kwargs,
                    )
                )
            if data["news_sentiment_score"] is not None:
                db.add(
                    NewsSentiment(
                        ipo_id=ipo.id,
                        sector=data["sector"],
                        headline=f"Pre-IPO media tone aggregate for {data['company_name']}",
                        sentiment_score=data["news_sentiment_score"],
                        sentiment_scope="company",
                        **prov_kwargs,
                    )
                )

    db.commit()
    record_audit_event(
        db,
        action="historical_csv_ingested",
        entity_type="ipo_batch",
        user_id=actor_user_id,
        details={"total_rows": total_rows, "inserted": inserted, "updated": updated, "rejected": rejected},
    )
    return {
        "total_rows": total_rows,
        "inserted_ipos": inserted,
        "updated_ipos": updated,
        "rejected_rows": rejected,
        "warnings": all_warnings[:50],
        "errors": all_errors[:50],
    }


def ingest_historical_file(
    db: Session,
    file_bytes: bytes,
    filename: str,
    actor_user_id: Optional[str] = None,
    auto_verify: bool = False,
) -> Dict[str, Any]:
    """Unified historical importer supporting CSV, Excel (.xlsx/.xls), and JSON formats."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        return ingest_historical_csv(
            db,
            file_bytes.decode("utf-8", errors="ignore"),
            actor_user_id=actor_user_id,
            auto_verify=auto_verify,
        )
    if lower.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(file_bytes))
        csv_buf = df.to_csv(index=False)
        return ingest_historical_csv(db, csv_buf, actor_user_id=actor_user_id, auto_verify=auto_verify)
    if lower.endswith(".json"):
        raw = json.loads(file_bytes.decode("utf-8"))
        rows = raw if isinstance(raw, list) else raw.get("data", [])
        if not rows:
            return {"total_rows": 0, "inserted_ipos": 0, "updated_ipos": 0, "rejected_rows": 0, "warnings": [], "errors": ["Empty JSON payload."]}
        df = pd.DataFrame(rows)
        return ingest_historical_csv(db, df.to_csv(index=False), actor_user_id=actor_user_id, auto_verify=auto_verify)
    return {
        "total_rows": 0,
        "inserted_ipos": 0,
        "updated_ipos": 0,
        "rejected_rows": 0,
        "warnings": [],
        "errors": ["Unsupported import format. Use .csv, .xlsx, .xls, or .json."],
    }


def generate_data_coverage_report(db: Session) -> Dict[str, Any]:
    """Compute genuine historical & financial feature coverage statistics across years and boards."""
    hist_rows = db.query(HistoricalListing).all()
    ipos = db.query(IPO).all()
    yearly: Dict[str, Dict[str, int]] = {}
    for h in hist_rows:
        yr = str(h.listing_date.year)
        bucket = yearly.setdefault(yr, {"total": 0, "mainboard": 0, "sme": 0, "verified": 0})
        bucket["total"] += 1
        if h.ipo and h.ipo.board_type == "sme":
            bucket["sme"] += 1
        else:
            bucket["mainboard"] += 1
        if h.is_verified:
            bucket["verified"] += 1

    missing_fin = sum(1 for i in ipos if not i.slug.startswith("sim-hist-") and len(i.financial_statements) == 0)
    stale_count = sum(1 for i in ipos if not i.is_simulated_demo and i.last_synced_at is None)

    summary = {
        "total_ipos": len(ipos),
        "historical_listings_count": len(hist_rows),
        "missing_financials_count": missing_fin,
        "stale_or_unsynced_count": stale_count,
        "yearly_coverage": dict(sorted(yearly.items())),
    }
    db.add(
        DataQualityReport(
            report_scope="platform_coverage",
            total_records=len(ipos),
            missing_financials_count=missing_fin,
            stale_records_count=stale_count,
            coverage_summary=summary,
        )
    )
    db.commit()
    return summary
