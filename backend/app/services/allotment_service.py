from __future__ import annotations

import math
from typing import Any, Dict, List

from app.schemas.allotment import AllotmentCalculationRequest


def calculate_ipo_allotment_probability(req: AllotmentCalculationRequest) -> Dict[str, Any]:
    """Estimate IPO allotment probability using SEBI category-specific mechanisms.

    Explicitly avoids the naive `1 / subscription_multiple` fallacy for Retail,
    sNII, and bNII categories where SEBI enforces minimum-lot lottery rules.
    """
    lot_value_inr = req.issue_price * req.lot_size
    required_investment_inr = round(lot_value_inr * req.lots_applied, 2)
    max_allottees_by_shares = max(1, req.category_reserved_shares // req.lot_size)

    assumptions: List[str] = []
    limitations: List[str] = [
        "Technical rejections (UPI mandate failures, invalid PAN/demat) alter final valid application pools.",
        "Actual registrar basis of allotment is finalized only after ASBA/UPI reconciliation.",
    ]

    if req.category == "retail":
        mechanism = "SEBI Retail Individual Investor (RII) 1-Lot Lottery Mechanism"
        if req.lots_applied * lot_value_inr > 200000:
            limitations.append(
                f"Applied value (INR {required_investment_inr:,.0f}) exceeds the INR 2,00,000 Retail ceiling; "
                "such applications are categorized under NII."
            )

        if req.valid_applications_count and req.valid_applications_count > 0:
            est_applicants = float(req.valid_applications_count)
            data_avail = "Exact valid retail application count provided."
        else:
            # Estimate distinct retail applicants: if subscription > 1x, applicants tend to apply ~1.15 lots on avg
            avg_lots_per_applicant = 1.0 if req.subscription_multiple <= 1.0 else 1.15
            est_applicants = max(
                1.0,
                (req.category_reserved_shares * max(0.01, req.subscription_multiple))
                / (req.lot_size * avg_lots_per_applicant),
            )
            data_avail = "Derived from category reserved shares and disclosed retail subscription multiple."
            assumptions.append(
                f"Assumed average {avg_lots_per_applicant:.2f} lots per retail application when converting share-level "
                "subscription multiple into distinct applicant count (SEBI treats all valid retail bids equally for 1-lot lottery)."
            )

        if est_applicants <= max_allottees_by_shares:
            prob_pct = 100.0
            exp_lots = min(float(req.lots_applied), (req.category_reserved_shares / max(1.0, est_applicants)) / req.lot_size)
            assumptions.append("Category is undersubscribed or fully covered at 1 lot per applicant -> firm allotment.")
        else:
            prob_pct = (max_allottees_by_shares / est_applicants) * 100.0
            exp_lots = prob_pct / 100.0
            assumptions.append(
                f"Oversubscribed retail pool: {max_allottees_by_shares:,} minimum-lot winners drawn from ~{int(est_applicants):,} valid applicants. "
                "Applying for >1 retail lot does NOT increase lottery odds when oversubscribed."
            )

    elif req.category in {"snii", "bnii"}:
        # Minimum NII application lot count exceeding INR 2,00,000
        min_nii_lots = max(1, math.ceil(200001.0 / lot_value_inr))
        if req.category == "snii":
            mechanism = "SEBI Small NII (sNII: INR 2L to 10L) 1/3rd Quota Minimum-Lot Lottery"
            sub_quota_shares = max(req.lot_size, int(req.category_reserved_shares * (1.0 / 3.0)))
        else:
            mechanism = "SEBI Big NII (bNII: > INR 10L) 2/3rd Quota Minimum-Lot Lottery"
            sub_quota_shares = max(req.lot_size, int(req.category_reserved_shares * (2.0 / 3.0)))

        min_allotment_shares = min_nii_lots * req.lot_size
        max_nii_winners = max(1, sub_quota_shares // min_allotment_shares)

        if req.valid_applications_count and req.valid_applications_count > 0:
            est_applicants = float(req.valid_applications_count)
            data_avail = "Exact valid category application count provided."
        else:
            avg_lots_per_bidder = max(min_nii_lots, req.lots_applied) if req.category == "bnii" else min_nii_lots * 1.25
            est_applicants = max(
                1.0,
                (sub_quota_shares * max(0.01, req.subscription_multiple))
                / (req.lot_size * avg_lots_per_bidder),
            )
            data_avail = "Derived from NII sub-quota share pool and category subscription multiple."
            assumptions.append(
                f"Minimum NII allotment block is {min_nii_lots} lots (INR {min_allotment_shares * req.issue_price:,.0f}); "
                "allotment proceeds via computerized draw of minimum-NII lots when oversubscribed."
            )

        if est_applicants <= max_nii_winners:
            prob_pct = 100.0
            exp_lots = float(min_nii_lots)
        else:
            prob_pct = (max_nii_winners / est_applicants) * 100.0
            exp_lots = (prob_pct / 100.0) * min_nii_lots

    else:  # qib
        mechanism = "SEBI QIB Strictly Proportional Allotment Mechanism"
        data_avail = "Based on disclosed QIB subscription multiple."
        if req.subscription_multiple <= 1.0:
            prob_pct = 100.0
            exp_lots = float(req.lots_applied)
        else:
            # Proportional share receipt; expected fraction = 1 / subscription_multiple
            prop_fraction = 1.0 / req.subscription_multiple
            exp_lots = req.lots_applied * prop_fraction
            # Probability of receiving at least 1 share/lot under proportional allocation
            prob_pct = min(100.0, prop_fraction * 100.0 if req.lots_applied == 1 else min(99.5, exp_lots * 100.0))
        assumptions.append("QIB allotment is strictly proportional to bid size rather than lottery-based.")

    prob_pct = round(max(0.01, min(100.0, prob_pct)), 2)

    return {
        "category": req.category,
        "mechanism_used": mechanism,
        "estimated_allotment_probability_pct": prob_pct,
        "expected_lots_allotted": round(exp_lots, 3),
        "required_investment_inr": required_investment_inr,
        "capital_blocked_inr": required_investment_inr,
        "min_lot_size": req.lot_size,
        "shares_per_lot": req.lot_size,
        "assumptions": assumptions,
        "data_availability": data_avail,
        "limitations": limitations,
    }
