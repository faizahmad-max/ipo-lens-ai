from __future__ import annotations

from app.schemas.allotment import AllotmentCalculationRequest
from app.services.allotment_service import calculate_ipo_allotment_probability


def test_retail_lottery_vs_naive_inverse():
    # Retail probability is NOT 1 / share_subscription_multiple when avg lots > 1 or undersubscribed
    req = AllotmentCalculationRequest(
        category="retail",
        issue_price=500.0,
        lot_size=30,
        lots_applied=3,  # Applying 3 lots does NOT triple retail lottery odds
        category_reserved_shares=3_000_000,
        subscription_multiple=10.0,
    )
    res_3_lots = calculate_ipo_allotment_probability(req)

    req_1_lot = req.model_copy(update={"lots_applied": 1})
    res_1_lot = calculate_ipo_allotment_probability(req_1_lot)

    assert res_3_lots["estimated_allotment_probability_pct"] == res_1_lot["estimated_allotment_probability_pct"]
    assert res_3_lots["required_investment_inr"] == 3 * 500.0 * 30
    assert "Lottery" in res_3_lots["mechanism_used"]


def test_qib_proportional_allotment():
    req = AllotmentCalculationRequest(
        category="qib",
        issue_price=400.0,
        lot_size=37,
        lots_applied=10,
        category_reserved_shares=5_000_000,
        subscription_multiple=20.0,
    )
    res = calculate_ipo_allotment_probability(req)
    assert res["expected_lots_allotted"] == 0.5
    assert "Proportional" in res["mechanism_used"]
