from __future__ import annotations

from app.services.ingestion_service import compute_listing_return, validate_csv_row


def test_listing_return_computation():
    ret_pos, cls_pos = compute_listing_return(100.0, 125.0)
    assert ret_pos == 25.0
    assert cls_pos == "positive"

    ret_neg, cls_neg = compute_listing_return(200.0, 170.0)
    assert ret_neg == -15.0
    assert cls_neg == "negative"

    ret_flat, cls_flat = compute_listing_return(250.0, 250.0)
    assert ret_flat == 0.0
    assert cls_flat == "flat"


def test_csv_validation_rejects_gmp_and_date_leakage():
    bad_row_gmp = {
        "company_name": "Bad Co",
        "slug": "bad-co",
        "industry": "Tech",
        "sector": "Tech",
        "board_type": "mainboard",
        "exchange_selected": "NSE",
        "listing_date": "2025-05-10",
        "open_date": "2025-05-12",  # invalid: listing before open
        "close_date": "2025-05-08",
        "issue_price": "100",
        "listing_open_price": "110",
        "total_issue_size_cr": "500",
        "gmp_pct": "25",  # prohibited GMP column
        "source": "Test",
        "observation_timestamp": "2025-05-10T09:15:00+05:30",
        "units": "INR",
        "data_quality_status": "verified",
    }
    norm, _warn, errs = validate_csv_row(bad_row_gmp, 2)
    assert norm is None
    assert any("GMP" in e for e in errs)
    assert any("precedes" in e for e in errs)
