from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from ml.contracts import FORECAST_STAGES, PROHIBITED_FEATURE_SUBSTRINGS, STAGE_SUBSCRIPTION_ACCESS

MODEL_FEATURE_COLUMNS: List[str] = [
    # A. Financial features
    "revenue_cagr_3y_pct",
    "pat_growth_pct",
    "ebitda_margin_pct",
    "debt_to_equity",
    "roe_pct",
    "roce_pct",
    "eps_growth_pct",
    "ocf_to_pat_ratio",
    # B. Valuation features
    "ipo_pe_ratio",
    "peer_median_pe",
    "relative_pe_discount",
    "is_loss_making",
    "pb_ratio",
    "ev_ebitda",
    # C. Subscription features (strictly stage-gated to prevent future leakage)
    "log_qib_x",
    "log_nii_x",
    "log_retail_x",
    "qib_momentum_x",
    # D. Market features
    "nifty_5d_return_pct",
    "nifty_10d_return_pct",
    "nifty_30d_return_pct",
    "india_vix",
    "sector_30d_return_pct",
    "market_breadth_adv_dec",
    "recent_ipo_avg_gain_pct",
    # E. Structural features
    "log_issue_size_cr",
    "fresh_issue_pct",
    "ofs_pct",
    "promoter_dilution_pct",
    "company_age_years",
    "lead_manager_hist_pos_rate",
    # F. Sentiment & RHP features
    "news_sentiment_score",
    "sector_sentiment_score",
    "rhp_risk_score",
]


def _safe_float(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        f = float(v)
        if np.isnan(f) or np.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def assert_no_prohibited_features(columns: List[str]) -> None:
    for col in columns:
        lower = col.lower()
        for banned in PROHIBITED_FEATURE_SUBSTRINGS:
            if banned in lower:
                raise ValueError(f"Prohibited or leakage feature detected: {col}")


def build_stage_feature_dict(record: Dict[str, Any], forecast_stage: str = "after_close") -> Dict[str, Optional[float]]:
    """Construct stage-safe feature vector ensuring zero future data leakage.

    - `before_open`: masks ALL subscription features to None.
    - `day_1_eod`: uses ONLY `qib_day1_x`, masks final QIB/NII/Retail.
    - `day_2_eod`: uses `qib_day2_x` and Day-2/Day-1 momentum, masks final figures.
    - `before_deadline` / `after_close` / `before_listing`: uses final/latest subscription.
    """
    if forecast_stage not in FORECAST_STAGES:
        raise ValueError(f"Unsupported forecast_stage: {forecast_stage}")

    allowed_sub = STAGE_SUBSCRIPTION_ACCESS[forecast_stage]

    issue_size = _safe_float(record.get("total_issue_size_cr"))
    fresh_cr = _safe_float(record.get("fresh_issue_cr"))
    ofs_cr = _safe_float(record.get("ofs_cr"))
    pre_prom = _safe_float(record.get("promoter_holding_pre_pct"))
    post_prom = _safe_float(record.get("promoter_holding_post_pct"))

    fresh_pct = (fresh_cr / issue_size) if (fresh_cr is not None and issue_size and issue_size > 0) else None
    ofs_pct = (ofs_cr / issue_size) if (ofs_cr is not None and issue_size and issue_size > 0) else None
    dilution = (pre_prom - post_prom) if (pre_prom is not None and post_prom is not None) else None

    ipo_pe = _safe_float(record.get("ipo_pe_ratio"))
    peer_pe = _safe_float(record.get("peer_median_pe"))
    is_loss = 1.0 if ipo_pe is None else 0.0
    if ipo_pe is not None and peer_pe is not None and peer_pe > 0:
        # Positive = discount relative to peers; negative = premium relative to peers
        rel_discount = (peer_pe - ipo_pe) / peer_pe
    else:
        rel_discount = None

    # Stage-gated subscription extraction
    log_qib: Optional[float] = None
    log_nii: Optional[float] = None
    log_ret: Optional[float] = None
    qib_mom: Optional[float] = None

    d1 = _safe_float(record.get("qib_day1_x"))
    d2 = _safe_float(record.get("qib_day2_x"))
    qf = _safe_float(record.get("qib_final_x"))
    nf = _safe_float(record.get("nii_final_x"))
    rf = _safe_float(record.get("retail_final_x"))

    if "final" in allowed_sub:
        if qf is not None:
            log_qib = float(np.log1p(max(0.0, qf)))
        if nf is not None:
            log_nii = float(np.log1p(max(0.0, nf)))
        if rf is not None:
            log_ret = float(np.log1p(max(0.0, rf)))
        if qf is not None and d1 is not None and d1 > 0:
            qib_mom = float(np.log1p(qf / max(0.1, d1)))
    elif "day_2" in allowed_sub:
        if d2 is not None:
            log_qib = float(np.log1p(max(0.0, d2)))
        if d2 is not None and d1 is not None:
            qib_mom = float(np.log1p(max(0.0, d2 - d1)))
    elif "day_1" in allowed_sub:
        if d1 is not None:
            log_qib = float(np.log1p(max(0.0, d1)))

    features: Dict[str, Optional[float]] = {
        "revenue_cagr_3y_pct": _safe_float(record.get("revenue_cagr_3y_pct")),
        "pat_growth_pct": _safe_float(record.get("pat_growth_pct")),
        "ebitda_margin_pct": _safe_float(record.get("ebitda_margin_pct")),
        "debt_to_equity": _safe_float(record.get("debt_to_equity")),
        "roe_pct": _safe_float(record.get("roe_pct")),
        "roce_pct": _safe_float(record.get("roce_pct")),
        "eps_growth_pct": _safe_float(record.get("eps_growth_pct")),
        "ocf_to_pat_ratio": _safe_float(record.get("ocf_to_pat_ratio")),
        "ipo_pe_ratio": ipo_pe,
        "peer_median_pe": peer_pe,
        "relative_pe_discount": rel_discount,
        "is_loss_making": is_loss,
        "pb_ratio": _safe_float(record.get("pb_ratio")),
        "ev_ebitda": _safe_float(record.get("ev_ebitda")),
        "log_qib_x": log_qib,
        "log_nii_x": log_nii,
        "log_retail_x": log_ret,
        "qib_momentum_x": qib_mom,
        "nifty_5d_return_pct": _safe_float(record.get("nifty_5d_return_pct")),
        "nifty_10d_return_pct": _safe_float(record.get("nifty_10d_return_pct")),
        "nifty_30d_return_pct": _safe_float(record.get("nifty_30d_return_pct")),
        "india_vix": _safe_float(record.get("india_vix")),
        "sector_30d_return_pct": _safe_float(record.get("sector_30d_return_pct")),
        "market_breadth_adv_dec": _safe_float(record.get("market_breadth_adv_dec")),
        "recent_ipo_avg_gain_pct": _safe_float(record.get("recent_ipo_avg_gain_pct")),
        "log_issue_size_cr": float(np.log1p(issue_size)) if (issue_size and issue_size > 0) else None,
        "fresh_issue_pct": fresh_pct,
        "ofs_pct": ofs_pct,
        "promoter_dilution_pct": dilution,
        "company_age_years": _safe_float(record.get("company_age_years")),
        "lead_manager_hist_pos_rate": _safe_float(record.get("lead_manager_hist_pos_rate")),
        "news_sentiment_score": _safe_float(record.get("news_sentiment_score")),
        "sector_sentiment_score": _safe_float(record.get("sector_sentiment_score")),
        "rhp_risk_score": _safe_float(record.get("rhp_risk_score")),
    }
    assert_no_prohibited_features(list(features.keys()))
    return features


def dataframe_from_csv(df_raw: pd.DataFrame, forecast_stage: str = "after_close") -> pd.DataFrame:
    """Transform raw historical dataframe into strictly ordered, leakage-free feature matrix."""
    df = df_raw.copy()
    df["listing_date"] = pd.to_datetime(df["listing_date"])
    df = df.sort_values("listing_date").reset_index(drop=True)

    # Verify zero GMP columns in input
    for c in df.columns:
        if "gmp" in c.lower() or "grey_market" in c.lower():
            raise ValueError(f"Input dataset contains prohibited GMP column: {c}")

    feat_rows = [
        build_stage_feature_dict(row.to_dict(), forecast_stage=forecast_stage)
        for _, row in df.iterrows()
    ]
    X = pd.DataFrame(feat_rows, columns=MODEL_FEATURE_COLUMNS)

    # Target calculations
    issue_price = df["issue_price"].astype(float)
    open_price = df["listing_open_price"].astype(float)
    close_price = pd.to_numeric(df.get("listing_close_price"), errors="coerce")

    X["listing_date"] = df["listing_date"]
    X["board_type"] = df["board_type"].str.lower()
    X["slug"] = df["slug"]
    X["company_name"] = df["company_name"]
    X["industry"] = df["industry"]
    X["sector"] = df["sector"]
    X["issue_price"] = issue_price
    X["listing_open_price"] = open_price
    X["target_open_return_pct"] = ((open_price - issue_price) / issue_price) * 100.0
    X["target_close_return_pct"] = ((close_price - issue_price) / issue_price) * 100.0
    X["target_is_positive"] = (X["target_open_return_pct"] > 0.05).astype(int)
    X["target_outcome_class"] = np.where(
        X["target_open_return_pct"].abs() < 0.05,
        "flat",
        np.where(X["target_open_return_pct"] > 0, "positive", "negative"),
    )
    return X
