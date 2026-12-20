from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.db.models import (
    FeatureSnapshot,
    IPO,
    MLFeature,
    MarketSnapshot,
    ModelVersion,
    NewsSentiment,
    Prediction,
)
from app.services.prediction_service import extract_ipo_feature_record, generate_ipo_prediction
from ml.features import build_stage_feature_dict


def run_automated_forecast_pipeline(
    db: Session,
    ipo: IPO,
    forecast_stage: str = "after_close",
) -> Optional[Prediction]:
    """Automated ML execution loop (Section 14):
    1. Validate data -> 2. Store timestamped FeatureSnapshot & MLFeature ->
    3. Load approved model -> 4. Store immutable Prediction & SHAP explanation.
    Never generates artificial probabilities if a trained model is unavailable.
    """
    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    latest_sent = db.query(NewsSentiment).filter(NewsSentiment.ipo_id == ipo.id).order_by(NewsSentiment.observation_timestamp.desc()).first()

    # Step 1 & 2: Build stage-safe features and persist timestamped snapshot
    rec = extract_ipo_feature_record(ipo, latest_mkt, latest_sent)
    feat_dict = build_stage_feature_dict(rec, forecast_stage=forecast_stage if forecast_stage != "before_deadline" else "day_2_eod")
    present = sum(1 for v in feat_dict.values() if v is not None)
    completeness_pct = round((present / max(1, len(feat_dict))) * 100.0, 1)
    missing = [k for k, v in feat_dict.items() if v is None]
    now = datetime.now(timezone.utc)

    fs_row = FeatureSnapshot(
        ipo_id=ipo.id,
        forecast_stage=forecast_stage,
        as_of_timestamp=now,
        features_json=feat_dict,
        data_completeness_pct=completeness_pct,
        missing_fields=missing,
    )
    db.add(fs_row)
    db.add(
        MLFeature(
            ipo_id=ipo.id,
            forecast_stage=forecast_stage,
            as_of_timestamp=now,
            feature_vector=feat_dict,
            completeness_pct=completeness_pct,
        )
    )
    db.flush()

    # Step 3 & 4: Run calibrated inference as internal research engine
    result = generate_ipo_prediction(
        ipo=ipo,
        latest_market=latest_mkt,
        latest_sentiment=latest_sent,
        forecast_stage=forecast_stage,
        user_role="researcher",
    )

    if result.get("prob_positive") is None:
        db.commit()
        return None

    mv = None
    if result.get("model_version"):
        mv = db.query(ModelVersion).filter(ModelVersion.version_tag == result["model_version"]).first()
        if not mv:
            mv = ModelVersion(
                version_tag=result["model_version"],
                algorithm_name="catboost_calibrated",
                board_scope=ipo.board_type,
                target_definition="((listing_open - issue_price)/issue_price)*100",
                uses_gmp=False,
                artifact_path=f"backend/ml/artifacts/model_bundle_{ipo.board_type}.pkl",
                is_active_production=True,
            )
            db.add(mv)
            db.flush()

    pred = Prediction(
        ipo_id=ipo.id,
        model_version_id=mv.id if mv else None,
        feature_snapshot_id=fs_row.id,
        forecast_stage=forecast_stage,
        forecast_mode=result["forecast_mode"],
        forecast_timestamp=now,
        prob_positive=result["prob_positive"],
        prob_negative=result["prob_negative"],
        prob_flat=result["prob_flat"],
        expected_return_pct=result["expected_return_pct"],
        interval_low_pct=result["interval_low_pct"],
        interval_high_pct=result["interval_high_pct"],
        model_uncertainty=result["model_uncertainty"],
        data_completeness_pct=result["data_completeness_pct"],
        return_distribution_bins=result["return_distribution_bins"],
        shap_contributions=result["shap_contributions"],
        status_message=result["summary_en"],
        is_immutable=True,
    )
    db.add(pred)
    db.commit()
    db.refresh(pred)
    return pred
