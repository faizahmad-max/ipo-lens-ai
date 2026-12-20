from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from ml.features import build_stage_feature_dict

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def load_model_bundle(board_scope: str = "mainboard") -> Optional[Dict[str, Any]]:
    path = ARTIFACTS_DIR / f"model_bundle_{board_scope}.pkl"
    if not path.exists():
        path = ARTIFACTS_DIR / "model_bundle_mainboard.pkl"
    if not path.exists():
        return None
    with path.open("rb") as f:
        return pickle.load(f)


def find_similar_historical_ipos(
    target_record: Dict[str, Any],
    target_ipo_id: str,
    target_industry: str,
    top_k: int = 8,
    board_scope: str = "mainboard",
) -> Dict[str, Any]:
    """Find closest historical IPOs using standardized feature vectors and Euclidean distance."""
    bundle = load_model_bundle(board_scope=board_scope)
    if not bundle or "similarity" not in bundle:
        return {
            "target_ipo_id": target_ipo_id,
            "comparable_count": 0,
            "historical_positive_rate_pct": None,
            "median_listing_return_pct": None,
            "average_listing_return_pct": None,
            "best_historical_return_pct": None,
            "worst_historical_return_pct": None,
            "comparables": [],
        }

    sim = bundle["similarity"]
    sim_features: List[str] = sim["features"]
    feat_dict = build_stage_feature_dict(target_record, forecast_stage="after_close")
    row_df = pd.DataFrame([{k: feat_dict.get(k) for k in sim_features}], columns=sim_features)
    X_vec = sim["scaler"].transform(sim["imputer"].transform(row_df))

    distances, indices = sim["knn"].kneighbors(X_vec, n_neighbors=min(top_k + 2, len(sim["metadata"])))
    meta_records = sim["metadata"]

    comparables: List[Dict[str, Any]] = []
    for dist, idx in zip(distances[0], indices[0]):
        rec = meta_records[int(idx)]
        if rec["slug"] == target_record.get("slug"):
            continue
        sim_score = round(float(100.0 / (1.0 + dist)), 1)
        reasons: List[str] = []
        if rec["industry"] == target_industry:
            reasons.append(f"Same industry ({target_industry})")
        if rec.get("log_issue_size_cr") is not None and feat_dict.get("log_issue_size_cr") is not None:
            if abs(rec["log_issue_size_cr"] - feat_dict["log_issue_size_cr"]) < 0.7:
                reasons.append("Comparable issue size")
        if rec.get("revenue_cagr_3y_pct") is not None and feat_dict.get("revenue_cagr_3y_pct") is not None:
            if abs(rec["revenue_cagr_3y_pct"] - feat_dict["revenue_cagr_3y_pct"]) < 10.0:
                reasons.append("Similar revenue growth profile")
        if rec.get("ipo_pe_ratio") is not None and feat_dict.get("ipo_pe_ratio") is not None:
            if abs(rec["ipo_pe_ratio"] - feat_dict["ipo_pe_ratio"]) < 10.0:
                reasons.append("Comparable P/E valuation band")
        if not reasons:
            reasons.append("Multi-factor nearest neighbor across market & financial profile")

        qib_x = round(float(np.expm1(rec["log_qib_x"])), 2) if rec.get("log_qib_x") is not None else None
        ret_x = round(float(np.expm1(rec["log_retail_x"])), 2) if rec.get("log_retail_x") is not None else None
        tot_x = round(qib_x * 0.5 + ret_x * 0.35, 2) if (qib_x is not None and ret_x is not None) else None

        comparables.append({
            "ipo_id": rec["slug"],
            "company_name": rec["company_name"],
            "industry": rec["industry"],
            "listing_date": rec["listing_date"],
            "issue_size_cr": round(float(np.expm1(rec["log_issue_size_cr"])), 2) if rec.get("log_issue_size_cr") else 0.0,
            "pe_ratio": round(float(rec["ipo_pe_ratio"]), 1) if rec.get("ipo_pe_ratio") is not None and not np.isnan(rec["ipo_pe_ratio"]) else None,
            "revenue_growth_pct": round(float(rec["revenue_cagr_3y_pct"]), 1) if rec.get("revenue_cagr_3y_pct") is not None and not np.isnan(rec["revenue_cagr_3y_pct"]) else None,
            "qib_x": qib_x,
            "total_x": tot_x,
            "listing_open_return_pct": round(float(rec["target_open_return_pct"]), 2),
            "outcome_class": rec["target_outcome_class"],
            "similarity_score": sim_score,
            "matching_reasons": reasons,
        })
        if len(comparables) >= top_k:
            break

    rets = [c["listing_open_return_pct"] for c in comparables]
    pos_rate = (sum(1 for r in rets if r > 0.05) / len(rets) * 100.0) if rets else None

    return {
        "target_ipo_id": target_ipo_id,
        "comparable_count": len(comparables),
        "historical_positive_rate_pct": round(pos_rate, 1) if pos_rate is not None else None,
        "median_listing_return_pct": round(float(np.median(rets)), 2) if rets else None,
        "average_listing_return_pct": round(float(np.mean(rets)), 2) if rets else None,
        "best_historical_return_pct": round(float(max(rets)), 2) if rets else None,
        "worst_historical_return_pct": round(float(min(rets)), 2) if rets else None,
        "comparables": comparables,
    }
