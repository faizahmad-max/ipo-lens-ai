from __future__ import annotations

import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import mlflow
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from ml.backtest import build_candidate_models, build_quantile_pipelines, run_chronological_walk_forward
from ml.features import MODEL_FEATURE_COLUMNS, dataframe_from_csv

ROOT_DIR = Path(__file__).resolve().parents[2]
ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
SAMPLE_CSV = ROOT_DIR / "data" / "sample" / "historical_ipos_sample.csv"

SIMILARITY_FEATURES = [
    "log_issue_size_cr",
    "revenue_cagr_3y_pct",
    "ebitda_margin_pct",
    "ipo_pe_ratio",
    "peer_median_pe",
    "debt_to_equity",
    "log_qib_x",
    "log_retail_x",
    "nifty_30d_return_pct",
    "india_vix",
]


def train_and_export(csv_path: Path = SAMPLE_CSV, board_scope: str = "mainboard") -> Dict[str, Any]:
    """Train leakage-free stage models, run walk-forward backtests, and export artifacts."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    df_raw = pd.read_csv(csv_path)
    df_board = df_raw[df_raw["board_type"].str.lower() == board_scope].copy()

    if len(df_board) < 40:
        raise ValueError(f"Insufficient historical evidence for {board_scope} ({len(df_board)} records).")

    # Primary stage evaluation + production artifact training across key stages
    stage_reports: Dict[str, Any] = {}
    stage_bundles: Dict[str, Any] = {}

    mlflow_dir = Path(__file__).resolve().parents[1] / "mlruns"
    mlflow.set_tracking_uri(mlflow_dir.as_uri())
    mlflow.set_experiment("ipo-lens-ai-chronological")

    for stage in ["before_open", "day_1_eod", "day_2_eod", "after_close"]:
        df_feat = dataframe_from_csv(df_board, forecast_stage=stage)
        backtest_report = run_chronological_walk_forward(df_feat, MODEL_FEATURE_COLUMNS)
        stage_reports[stage] = backtest_report

        active_cols = backtest_report["active_features"]
        X_full = df_feat[active_cols]
        y_full = df_feat["target_is_positive"].values
        y_ret_full = df_feat["target_open_return_pct"].values

        candidates = build_candidate_models()
        winner_name = backtest_report["winning_model"]
        if winner_name == "tree_ensemble":
            fitted_models = {}
            for m_name in ["xgboost", "lightgbm", "catboost"]:
                m = candidates[m_name]
                m.fit(X_full, y_full)
                fitted_models[m_name] = m
            clf_bundle = {"type": "ensemble", "models": fitted_models}
        else:
            m = candidates[winner_name]
            m.fit(X_full, y_full)
            clf_bundle = {"type": "single", "model": m}

        # Also fit a transparent Logistic Regression explainer reference + XGBoost explainer reference
        q_models = build_quantile_pipelines()
        for qk, qm in q_models.items():
            qm.fit(X_full, y_ret_full)

        # Compute training medians & stds for explainability fallback / input validation
        feature_stats = {}
        for col in active_cols:
            s = pd.to_numeric(X_full[col], errors="coerce").dropna()
            feature_stats[col] = {
                "median": float(s.median()) if len(s) else 0.0,
                "std": float(s.std()) if len(s) and float(s.std()) > 1e-6 else 1.0,
            }

        stage_bundles[stage] = {
            "active_features": active_cols,
            "winning_model": winner_name,
            "classifier_bundle": clf_bundle,
            "quantile_models": q_models,
            "feature_stats": feature_stats,
        }

        with mlflow.start_run(run_name=f"{board_scope}_{stage}_{winner_name}"):
            mlflow.log_param("board_scope", board_scope)
            mlflow.log_param("forecast_stage", stage)
            mlflow.log_param("winning_model", winner_name)
            mlflow.log_param("uses_gmp", False)
            w_metrics = backtest_report["models"][winner_name]
            mlflow.log_metric("brier_score", w_metrics["brier_score"])
            mlflow.log_metric("log_loss", w_metrics["log_loss"])
            mlflow.log_metric("roc_auc", w_metrics["roc_auc"])
            mlflow.log_metric("mae_return_pct", backtest_report["quantile_metrics"]["mae_return_pct"])

    # Build Historical Similarity KNN index on full after_close feature matrix
    df_sim_feat = dataframe_from_csv(df_raw, forecast_stage="after_close")
    sim_imputer = SimpleImputer(strategy="median")
    sim_scaler = StandardScaler()
    X_sim = sim_scaler.fit_transform(sim_imputer.fit_transform(df_sim_feat[SIMILARITY_FEATURES]))
    knn = NearestNeighbors(n_neighbors=min(12, len(df_sim_feat)), metric="euclidean")
    knn.fit(X_sim)

    sim_meta = df_sim_feat[[
        "slug", "company_name", "industry", "sector", "board_type", "listing_date",
        "issue_price", "target_open_return_pct", "target_outcome_class",
        "ipo_pe_ratio", "revenue_cagr_3y_pct", "log_issue_size_cr", "log_qib_x",
        "log_retail_x", "debt_to_equity",
    ]].copy()
    sim_meta["listing_date"] = sim_meta["listing_date"].dt.strftime("%Y-%m-%d")

    version_tag = f"v1.0.0-{board_scope}-nogmp"
    artifact_payload = {
        "version_tag": version_tag,
        "board_scope": board_scope,
        "uses_gmp": False,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data_source_label": "Simulated Historical Benchmark (2015-2025)" if "sample" in str(csv_path) else "Verified Historical Dataset",
        "stage_bundles": stage_bundles,
        "similarity": {
            "features": SIMILARITY_FEATURES,
            "imputer": sim_imputer,
            "scaler": sim_scaler,
            "knn": knn,
            "metadata": sim_meta.to_dict(orient="records"),
        },
    }

    pkl_path = ARTIFACTS_DIR / f"model_bundle_{board_scope}.pkl"
    with pkl_path.open("wb") as f:
        pickle.dump(artifact_payload, f)

    report_payload = {
        "version_tag": version_tag,
        "board_scope": board_scope,
        "uses_gmp": False,
        "trained_at": artifact_payload["trained_at"],
        "dataset_type": "simulated_demo_benchmark" if "sample" in str(csv_path) else "verified_historical",
        "stages": stage_reports,
    }
    report_path = ARTIFACTS_DIR / f"evaluation_report_{board_scope}.json"
    report_path.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")

    return report_payload


if __name__ == "__main__":
    report = train_and_export()
    after_close = report["stages"]["after_close"]
    print(f"Trained {report['version_tag']} | Winner (after_close): {after_close['winning_model']}")
    print("Winner metrics:", after_close["models"][after_close["winning_model"]])
    print("Baseline comparison:", after_close["baseline_comparison"])
    print("Quantile metrics:", after_close["quantile_metrics"])
