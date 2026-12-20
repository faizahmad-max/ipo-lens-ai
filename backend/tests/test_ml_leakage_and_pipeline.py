from __future__ import annotations

from ml.features import MODEL_FEATURE_COLUMNS, build_stage_feature_dict


def test_stage_feature_masking_prevents_future_leakage():
    sample_rec = {
        "total_issue_size_cr": 1000.0,
        "fresh_issue_cr": 700.0,
        "ofs_cr": 300.0,
        "qib_day1_x": 1.2,
        "qib_day2_x": 8.4,
        "qib_final_x": 65.0,
        "nii_final_x": 42.0,
        "retail_final_x": 18.0,
    }

    before_open = build_stage_feature_dict(sample_rec, forecast_stage="before_open")
    assert before_open["log_qib_x"] is None
    assert before_open["log_nii_x"] is None
    assert before_open["log_retail_x"] is None

    day1 = build_stage_feature_dict(sample_rec, forecast_stage="day_1_eod")
    # Day 1 must ONLY see qib_day1_x, never final subscription
    assert day1["log_qib_x"] is not None
    assert day1["log_qib_x"] < 1.0  # log1p(1.2) = 0.788, whereas log1p(65) > 4.1
    assert day1["log_nii_x"] is None
    assert day1["log_retail_x"] is None

    after_close = build_stage_feature_dict(sample_rec, forecast_stage="after_close")
    assert after_close["log_qib_x"] > 4.0
    assert after_close["log_nii_x"] is not None
    assert after_close["log_retail_x"] is not None


def test_no_gmp_in_model_feature_columns():
    for col in MODEL_FEATURE_COLUMNS:
        assert "gmp" not in col.lower()
        assert "grey_market" not in col.lower()
