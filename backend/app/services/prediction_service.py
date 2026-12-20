from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.core.compliance import COMPLIANCE_STATE
from app.db.models import (
    FinancialRatio,
    FinancialStatement,
    IPO,
    MarketSnapshot,
    NewsSentiment,
    Prediction,
    RiskFactor,
    SubscriptionSnapshot,
)
from ml.contracts import FEATURE_HUMAN_NAMES, RETURN_DISTRIBUTION_BINS
from ml.features import build_stage_feature_dict
from ml.similarity import load_model_bundle


def _normal_cdf(x: float, mean: float, std: float) -> float:
    if std <= 1e-6:
        return 1.0 if x >= mean else 0.0
    z = (x - mean) / (std * math.sqrt(2.0))
    return 0.5 * (1.0 + math.erf(z))


def _compute_8_bin_distribution(
    q10: float,
    q50: float,
    q90: float,
    prob_positive_pct: float,
    prob_flat_pct: float,
    prob_negative_pct: float,
) -> List[Dict[str, Any]]:
    """Compute 8 return-interval probabilities guaranteed to sum to 100.0%."""
    sigma = max(4.0, (q90 - q10) / 2.563)  # 80% normal interval width = 2 * 1.2815 * sigma
    raw_neg_edges = [
        ("Loss > 10%", None, -10.0),
        ("Loss 5% to 10%", -10.0, -5.0),
        ("Loss 0% to 5%", -5.0, -0.05),
    ]
    raw_pos_edges = [
        ("Gain 0% to 5%", 0.05, 5.0),
        ("Gain 5% to 10%", 5.0, 10.0),
        ("Gain 10% to 20%", 10.0, 20.0),
        ("Gain > 20%", 20.0, None),
    ]

    def bin_mass(lo: Optional[float], hi: Optional[float]) -> float:
        c_hi = 1.0 if hi is None else _normal_cdf(hi, q50, sigma)
        c_lo = 0.0 if lo is None else _normal_cdf(lo, q50, sigma)
        return max(1e-4, c_hi - c_lo)

    neg_masses = [bin_mass(lo, hi) for _, lo, hi in raw_neg_edges]
    neg_sum = sum(neg_masses)
    pos_masses = [bin_mass(lo, hi) for _, lo, hi in raw_pos_edges]
    pos_sum = sum(pos_masses)

    bins: List[Dict[str, Any]] = []
    for (label, lo, hi), m in zip(raw_neg_edges, neg_masses):
        bins.append({
            "label": label,
            "min_pct": lo,
            "max_pct": hi,
            "probability_pct": round((m / neg_sum) * prob_negative_pct, 1),
        })

    bins.append({
        "label": "Flat (0%)",
        "min_pct": -0.05,
        "max_pct": 0.05,
        "probability_pct": round(prob_flat_pct, 1),
    })

    for (label, lo, hi), m in zip(raw_pos_edges, pos_masses):
        bins.append({
            "label": label,
            "min_pct": lo,
            "max_pct": hi,
            "probability_pct": round((m / pos_sum) * prob_positive_pct, 1),
        })

    # Reconcile rounding drift so sum is strictly 100.0
    total = round(sum(b["probability_pct"] for b in bins), 1)
    diff = round(100.0 - total, 1)
    if abs(diff) > 0:
        max_idx = max(range(len(bins)), key=lambda i: bins[i]["probability_pct"])
        bins[max_idx]["probability_pct"] = round(max(0.0, bins[max_idx]["probability_pct"] + diff), 1)
    return bins


def _predict_prob(clf_bundle: Dict[str, Any], X_df: pd.DataFrame) -> float:
    if clf_bundle["type"] == "ensemble":
        probs = [float(m.predict_proba(X_df)[:, 1][0]) for m in clf_bundle["models"].values()]
        return float(np.mean(probs))
    return float(clf_bundle["model"].predict_proba(X_df)[:, 1][0])


def _compute_local_shap_contributions(
    clf_bundle: Dict[str, Any],
    q50_model: Any,
    X_row: pd.DataFrame,
    active_cols: List[str],
    feature_stats: Dict[str, Dict[str, float]],
) -> List[Dict[str, Any]]:
    """Compute baseline-referenced local Shapley-style marginal feature contributions."""
    baseline_row = {col: feature_stats[col]["median"] for col in active_cols}
    p_full = _predict_prob(clf_bundle, X_row)
    r_full = float(q50_model.predict(X_row)[0])

    contributions: List[Dict[str, Any]] = []
    for col in active_cols:
        val = X_row.iloc[0][col]
        if pd.isna(val):
            continue
        X_pert = X_row.copy()
        X_pert.loc[X_pert.index[0], col] = baseline_row[col]
        p_without = _predict_prob(clf_bundle, X_pert)
        r_without = float(q50_model.predict(X_pert)[0])
        delta_p_pp = (p_full - p_without) * 100.0
        delta_r_pct = r_full - r_without

        # Use probability pp impact when significant; supplement with return impact for calibrated plateaus
        impact = delta_p_pp if abs(delta_p_pp) >= 0.15 else (delta_r_pct * 0.6)
        if abs(impact) < 0.05:
            continue

        disp, pos_hi, neg_hi = FEATURE_HUMAN_NAMES.get(
            col,
            (
                col.replace("_", " ").title(),
                f"{col} model estimate ko positive direction mein support karta hai.",
                f"{col} model estimate par downward pressure daalta hai.",
            ),
        )
        direction = "positive" if impact > 0 else "negative"
        contributions.append({
            "feature": col,
            "display_name": disp,
            "direction": direction,
            "contribution": round(impact, 2),
            "explanation_en": (
                f"{disp} shifted expected model output by {impact:+.2f} pts relative to median historical baselines."
            ),
            "explanation_hinglish": pos_hi if impact > 0 else neg_hi,
        })

    contributions.sort(key=lambda x: abs(x["contribution"]), reverse=True)
    return contributions[:8]


def extract_ipo_feature_record(
    ipo: IPO,
    latest_market: Optional[MarketSnapshot],
    latest_sentiment: Optional[NewsSentiment],
    overrides: Optional[Dict[str, Optional[float]]] = None,
) -> Dict[str, Any]:
    """Assemble leakage-safe record dictionary from database entities."""
    stmts = sorted(ipo.financial_statements, key=lambda s: s.fiscal_year)
    latest_stmt: Optional[FinancialStatement] = stmts[-1] if stmts else None
    ratios = sorted(ipo.financial_ratios, key=lambda r: r.fiscal_year)
    latest_ratio: Optional[FinancialRatio] = ratios[-1] if ratios else None

    subs = sorted(ipo.subscription_snapshots, key=lambda s: s.day_number)
    d1_sub = next((s for s in subs if s.day_number == 1), None)
    d2_sub = next((s for s in subs if s.day_number == 2), None)
    latest_sub = subs[-1] if subs else None

    risks: List[RiskFactor] = ipo.risk_factors
    sev_weights = {"low": 0.15, "moderate": 0.35, "elevated": 0.55, "high": 0.75, "critical": 0.95}
    rhp_risk_score = (
        min(0.95, float(np.mean([sev_weights.get(r.severity, 0.35) for r in risks])))
        if risks
        else None
    )

    comp = ipo.company
    age_years = None
    if comp and comp.incorporation_date:
        age_years = round((datetime.now(timezone.utc).date() - comp.incorporation_date).days / 365.25, 1)

    rec: Dict[str, Any] = {
        "slug": ipo.slug,
        "total_issue_size_cr": ipo.total_issue_size_cr,
        "fresh_issue_cr": ipo.fresh_issue_cr,
        "ofs_cr": ipo.ofs_cr,
        "promoter_holding_pre_pct": ipo.promoter_holding_pre_pct,
        "promoter_holding_post_pct": ipo.promoter_holding_post_pct,
        "company_age_years": age_years,
        "revenue_cagr_3y_pct": latest_ratio.revenue_cagr_3y_pct if latest_ratio else (latest_stmt.revenue_growth_pct if latest_stmt else None),
        "pat_growth_pct": latest_ratio.pat_cagr_3y_pct if latest_ratio else None,
        "ebitda_margin_pct": latest_stmt.ebitda_margin_pct if latest_stmt else None,
        "debt_to_equity": latest_ratio.debt_to_equity if latest_ratio else None,
        "roe_pct": latest_ratio.roe_pct if latest_ratio else None,
        "roce_pct": latest_ratio.roce_pct if latest_ratio else None,
        "eps_growth_pct": latest_ratio.pat_cagr_3y_pct if latest_ratio else None,
        "ocf_to_pat_ratio": latest_ratio.ocf_to_pat_ratio if latest_ratio else None,
        "ipo_pe_ratio": latest_ratio.pe_ratio if latest_ratio else None,
        "peer_median_pe": latest_ratio.peer_median_pe if latest_ratio else None,
        "pb_ratio": latest_ratio.pb_ratio if latest_ratio else None,
        "ev_ebitda": latest_ratio.ev_ebitda if latest_ratio else None,
        "qib_day1_x": d1_sub.qib_x if d1_sub else None,
        "qib_day2_x": d2_sub.qib_x if d2_sub else None,
        "qib_final_x": latest_sub.qib_x if latest_sub else None,
        "nii_final_x": latest_sub.nii_x if latest_sub else None,
        "retail_final_x": latest_sub.retail_x if latest_sub else None,
        "nifty_5d_return_pct": latest_market.nifty_5d_return_pct if latest_market else None,
        "nifty_10d_return_pct": latest_market.nifty_10d_return_pct if latest_market else None,
        "nifty_30d_return_pct": latest_market.nifty_30d_return_pct if latest_market else None,
        "india_vix": latest_market.india_vix if latest_market else None,
        "sector_30d_return_pct": latest_market.nifty_30d_return_pct if latest_market else None,
        "market_breadth_adv_dec": latest_market.market_breadth_adv_dec if latest_market else None,
        "recent_ipo_avg_gain_pct": latest_market.recent_ipo_avg_gain_pct if latest_market else None,
        "lead_manager_hist_pos_rate": 0.68 if ipo.lead_managers else None,
        "news_sentiment_score": latest_sentiment.sentiment_score if latest_sentiment else None,
        "sector_sentiment_score": 0.12 if latest_market else None,
        "rhp_risk_score": rhp_risk_score,
    }

    if overrides:
        for k, v in overrides.items():
            if v is None:
                continue
            if k == "qib_x":
                rec["qib_final_x"] = v
                rec["qib_day2_x"] = rec["qib_day2_x"] or round(v * 0.25, 2)
                rec["qib_day1_x"] = rec["qib_day1_x"] or round(v * 0.08, 2)
            elif k == "nii_x":
                rec["nii_final_x"] = v
            elif k == "retail_x":
                rec["retail_final_x"] = v
            else:
                rec[k] = v

    return rec


def generate_ipo_prediction(
    ipo: IPO,
    latest_market: Optional[MarketSnapshot],
    latest_sentiment: Optional[NewsSentiment],
    forecast_stage: str = "after_close",
    user_role: str = "anonymous",
    overrides: Optional[Dict[str, Optional[float]]] = None,
) -> Dict[str, Any]:
    """Generate calibrated ML prediction with compliance gate, 8-bin distribution, and SHAP explanations."""
    now = datetime.now(timezone.utc)

    # Regulatory gating: private research mode restricts non-demo forecasts for public users
    is_restricted = False
    restriction_reason: Optional[str] = None
    if (
        COMPLIANCE_STATE.private_research_mode
        and not COMPLIANCE_STATE.public_forecasting_enabled
        and not ipo.is_simulated_demo
        and user_role not in {"admin", "researcher", "analyst"}
    ):
        is_restricted = True
        restriction_reason = (
            "IPO-specific forecasting is currently in Private Research Mode pending regulatory review. "
            "Sign in with an authorized researcher account or enable Demo Mode to inspect simulated analytics."
        )

    forecast_mode = "simulated_demo" if ipo.is_simulated_demo else "private_research"

    if is_restricted:
        return {
            "ipo_id": ipo.id,
            "ipo_slug": ipo.slug,
            "forecast_stage": forecast_stage,
            "forecast_mode": forecast_mode,
            "forecast_timestamp": now,
            "model_version": None,
            "uses_gmp": False,
            "is_restricted": True,
            "restriction_reason": restriction_reason,
            "prob_positive": None,
            "prob_negative": None,
            "prob_flat": None,
            "expected_return_pct": None,
            "interval_low_pct": None,
            "interval_high_pct": None,
            "model_uncertainty": "restricted",
            "data_completeness_pct": 0.0,
            "return_distribution_bins": [],
            "shap_contributions": [],
            "summary_en": restriction_reason,
            "summary_hinglish": "IPO-specific prediction abhi Private Research Mode mein restricted hai.",
        }

    bundle = load_model_bundle(board_scope=ipo.board_type)
    if not bundle:
        msg = "Insufficient historical evidence to generate a reliable estimate."
        return {
            "ipo_id": ipo.id,
            "ipo_slug": ipo.slug,
            "forecast_stage": forecast_stage,
            "forecast_mode": forecast_mode,
            "forecast_timestamp": now,
            "model_version": None,
            "uses_gmp": False,
            "is_restricted": False,
            "restriction_reason": None,
            "prob_positive": None,
            "prob_negative": None,
            "prob_flat": None,
            "expected_return_pct": None,
            "interval_low_pct": None,
            "interval_high_pct": None,
            "model_uncertainty": "insufficient_evidence",
            "data_completeness_pct": 0.0,
            "return_distribution_bins": [],
            "shap_contributions": [],
            "summary_en": msg,
            "summary_hinglish": "Reliable estimate generate karne ke liye abhi paryapt historical data uplabdh nahi hai.",
        }

    # Map stage to closest trained stage bundle
    stage_key = forecast_stage if forecast_stage in bundle["stage_bundles"] else "after_close"
    if forecast_stage == "before_deadline":
        stage_key = "day_2_eod"
    sb = bundle["stage_bundles"][stage_key]
    active_cols: List[str] = sb["active_features"]

    rec = extract_ipo_feature_record(ipo, latest_market, latest_sentiment, overrides=overrides)
    feat_dict = build_stage_feature_dict(rec, forecast_stage=stage_key)
    present_count = sum(1 for c in active_cols if feat_dict.get(c) is not None)
    completeness_pct = round((present_count / max(1, len(active_cols))) * 100.0, 1)

    if completeness_pct < 35.0:
        msg = "Insufficient historical evidence to generate a reliable estimate."
        return {
            "ipo_id": ipo.id,
            "ipo_slug": ipo.slug,
            "forecast_stage": forecast_stage,
            "forecast_mode": forecast_mode,
            "forecast_timestamp": now,
            "model_version": bundle["version_tag"],
            "uses_gmp": False,
            "is_restricted": False,
            "restriction_reason": None,
            "prob_positive": None,
            "prob_negative": None,
            "prob_flat": None,
            "expected_return_pct": None,
            "interval_low_pct": None,
            "interval_high_pct": None,
            "model_uncertainty": "insufficient_evidence",
            "data_completeness_pct": completeness_pct,
            "return_distribution_bins": [],
            "shap_contributions": [],
            "summary_en": msg,
            "summary_hinglish": "Feature completeness kam hone ke kaaran reliable estimate generate nahi kiya ja sakta.",
        }

    X_row = pd.DataFrame([{c: feat_dict.get(c) for c in active_cols}], columns=active_cols)
    raw_p_pos = _predict_prob(sb["classifier_bundle"], X_row)

    q_models = sb["quantile_models"]
    q10 = float(q_models["q10"].predict(X_row)[0])
    q50 = float(q_models["q50"].predict(X_row)[0])
    q90 = float(q_models["q90"].predict(X_row)[0])
    if q10 > q50:
        q10 = q50 - 5.0
    if q90 < q50:
        q90 = q50 + 5.0

    # Derive flat probability empirically around +/- 1.0% density bounded to [2%, 8%]
    spread = max(5.0, q90 - q10)
    flat_density = max(0.02, min(0.08, (_normal_cdf(1.0, q50, spread / 2.563) - _normal_cdf(-1.0, q50, spread / 2.563))))
    prob_flat = round(flat_density * 100.0, 1)
    remaining = round(100.0 - prob_flat, 1)
    prob_pos = round(max(1.0, min(remaining - 1.0, raw_p_pos * remaining)), 1)
    prob_neg = round(100.0 - prob_pos - prob_flat, 1)

    if spread > 38.0 or completeness_pct < 65.0:
        uncertainty = "high"
    elif spread > 24.0 or completeness_pct < 85.0:
        uncertainty = "moderate"
    else:
        uncertainty = "low"

    dist_bins = _compute_8_bin_distribution(q10, q50, q90, prob_pos, prob_flat, prob_neg)
    shap_contribs = _compute_local_shap_contributions(
        sb["classifier_bundle"], q_models["q50"], X_row, active_cols, sb["feature_stats"]
    )

    top_pos = [s["display_name"] for s in shap_contribs if s["direction"] == "positive"][:2]
    top_neg = [s["display_name"] for s in shap_contribs if s["direction"] == "negative"][:2]

    summary_en = (
        f"At the '{forecast_stage}' stage (data completeness {completeness_pct}%), the calibrated "
        f"{sb['winning_model']} model estimates a {prob_pos}% probability of positive listing, "
        f"{prob_neg}% negative, and {prob_flat}% flat, with an expected median return of {q50:+.1f}% "
        f"(80% interval: {q10:+.1f}% to {q90:+.1f}%)."
    )
    if top_pos:
        summary_en += f" Key supportive drivers: {', '.join(top_pos)}."
    if top_neg:
        summary_en += f" Key cautionary drivers: {', '.join(top_neg)}."

    summary_hinglish = (
        f"'{forecast_stage}' stage par (data completeness {completeness_pct}%), model ke anusaar "
        f"positive listing ki sambhavna {prob_pos}%, negative {prob_neg}% aur flat {prob_flat}% hai. "
        f"Expected median return {q50:+.1f}% (interval {q10:+.1f}% se {q90:+.1f}%) estimate kiya gaya hai."
    )

    return {
        "ipo_id": ipo.id,
        "ipo_slug": ipo.slug,
        "forecast_stage": forecast_stage,
        "forecast_mode": forecast_mode,
        "forecast_timestamp": now,
        "model_version": bundle["version_tag"],
        "uses_gmp": False,
        "is_restricted": False,
        "restriction_reason": None,
        "prob_positive": prob_pos,
        "prob_negative": prob_neg,
        "prob_flat": prob_flat,
        "expected_return_pct": round(q50, 2),
        "interval_low_pct": round(q10, 2),
        "interval_high_pct": round(q90, 2),
        "model_uncertainty": uncertainty,
        "data_completeness_pct": completeness_pct,
        "return_distribution_bins": dist_bins,
        "shap_contributions": shap_contribs,
        "summary_en": summary_en,
        "summary_hinglish": summary_hinglish,
    }
