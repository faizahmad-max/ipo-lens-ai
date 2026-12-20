from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingRegressor, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    brier_score_loss,
    f1_score,
    log_loss,
    mean_absolute_error,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from ml.features import MODEL_FEATURE_COLUMNS


def build_candidate_models(random_state: int = 42) -> Dict[str, Any]:
    """Return dictionary of baseline and ML classifier pipelines (zero GMP)."""
    return {
        "historical_base_rate": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("clf", DummyClassifier(strategy="prior")),
        ]),
        "logistic_regression": CalibratedClassifierCV(
            estimator=Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, C=0.5, random_state=random_state)),
            ]),
            method="sigmoid",
            cv=3,
        ),
        "random_forest": CalibratedClassifierCV(
            estimator=Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("clf", RandomForestClassifier(n_estimators=160, max_depth=6, min_samples_leaf=5, random_state=random_state)),
            ]),
            method="sigmoid",
            cv=3,
        ),
        "xgboost": CalibratedClassifierCV(
            estimator=Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("clf", XGBClassifier(
                    n_estimators=140,
                    max_depth=4,
                    learning_rate=0.05,
                    subsample=0.85,
                    colsample_bytree=0.85,
                    eval_metric="logloss",
                    random_state=random_state,
                    verbosity=0,
                )),
            ]),
            method="sigmoid",
            cv=3,
        ),
        "lightgbm": CalibratedClassifierCV(
            estimator=Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("clf", LGBMClassifier(
                    n_estimators=140,
                    max_depth=4,
                    learning_rate=0.05,
                    num_leaves=15,
                    min_child_samples=8,
                    random_state=random_state,
                    verbose=-1,
                )),
            ]),
            method="sigmoid",
            cv=3,
        ),
        "catboost": CalibratedClassifierCV(
            estimator=Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("clf", CatBoostClassifier(
                    iterations=180,
                    depth=4,
                    learning_rate=0.05,
                    random_seed=random_state,
                    verbose=0,
                )),
            ]),
            method="sigmoid",
            cv=3,
        ),
    }


def build_quantile_pipelines(random_state: int = 42) -> Dict[str, Pipeline]:
    """Train 10th, 50th (median), and 90th percentile return regressors."""
    return {
        "q10": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("reg", GradientBoostingRegressor(loss="quantile", alpha=0.10, n_estimators=120, max_depth=3, random_state=random_state)),
        ]),
        "q50": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("reg", GradientBoostingRegressor(loss="quantile", alpha=0.50, n_estimators=120, max_depth=3, random_state=random_state)),
        ]),
        "q90": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("reg", GradientBoostingRegressor(loss="quantile", alpha=0.90, n_estimators=120, max_depth=3, random_state=random_state)),
        ]),
    }


def compute_calibration_bins(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> List[Dict[str, Any]]:
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=n_bins, strategy="quantile")
    bins: List[Dict[str, Any]] = []
    for pt, pp in zip(prob_true, prob_pred):
        bins.append({
            "predicted_prob_mean": round(float(pp), 4),
            "observed_positive_rate": round(float(pt), 4),
        })
    return bins


def compute_data_drift(train_df: pd.DataFrame, test_df: pd.DataFrame, feature_cols: List[str]) -> Dict[str, Any]:
    """Check standardized mean shift (PSI-style z-shift) between chronological train and test windows."""
    drifted: List[Dict[str, Any]] = []
    for col in feature_cols:
        tr = pd.to_numeric(train_df[col], errors="coerce").dropna()
        te = pd.to_numeric(test_df[col], errors="coerce").dropna()
        if len(tr) < 10 or len(te) < 5:
            continue
        std = float(tr.std())
        if std < 1e-6:
            continue
        z_shift = abs(float(te.mean()) - float(tr.mean())) / std
        if z_shift >= 0.5:
            drifted.append({"feature": col, "standardized_shift": round(z_shift, 3)})
    drifted.sort(key=lambda x: x["standardized_shift"], reverse=True)
    return {
        "drifted_feature_count": len(drifted),
        "top_drifted_features": drifted[:8],
    }


def run_chronological_walk_forward(
    df_feat: pd.DataFrame,
    feature_cols: List[str] | None = None,
    min_train_fraction: float = 0.55,
    n_folds: int = 3,
) -> Dict[str, Any]:
    """Strict chronological walk-forward validation on unseen future folds."""
    cols = feature_cols or MODEL_FEATURE_COLUMNS
    df = df_feat.sort_values("listing_date").reset_index(drop=True)
    n = len(df)
    if n < 40:
        raise ValueError("Insufficient historical evidence (< 40 rows) for walk-forward backtest.")

    # Only pass columns that aren't completely null in the stage
    active_cols = [c for c in cols if df[c].notna().sum() >= 5]

    fold_size = max(10, int((1.0 - min_train_fraction) * n / n_folds))
    start_idx = max(25, n - (fold_size * n_folds))

    oof_preds: Dict[str, List[float]] = {name: [] for name in build_candidate_models().keys()}
    oof_q10: List[float] = []
    oof_q50: List[float] = []
    oof_q90: List[float] = []
    oof_indices: List[int] = []

    for fold in range(n_folds):
        split_start = start_idx + fold * fold_size
        split_end = n if fold == n_folds - 1 else min(n, split_start + fold_size)
        if split_end <= split_start:
            continue

        train_slice = df.iloc[:split_start]
        test_slice = df.iloc[split_start:split_end]

        X_train = train_slice[active_cols]
        y_train = train_slice["target_is_positive"].values
        y_ret_train = train_slice["target_open_return_pct"].values
        X_test = test_slice[active_cols]

        models = build_candidate_models()
        for name, model in models.items():
            model.fit(X_train, y_train)
            probs = model.predict_proba(X_test)[:, 1]
            oof_preds[name].extend(probs.tolist())

        q_models = build_quantile_pipelines()
        q_models["q10"].fit(X_train, y_ret_train)
        q_models["q50"].fit(X_train, y_ret_train)
        q_models["q90"].fit(X_train, y_ret_train)
        oof_q10.extend(q_models["q10"].predict(X_test).tolist())
        oof_q50.extend(q_models["q50"].predict(X_test).tolist())
        oof_q90.extend(q_models["q90"].predict(X_test).tolist())
        oof_indices.extend(test_slice.index.tolist())

    eval_df = df.loc[oof_indices].copy()
    y_true = eval_df["target_is_positive"].values
    y_ret_true = eval_df["target_open_return_pct"].values

    q10_arr = np.array(oof_q10)
    q50_arr = np.array(oof_q50)
    q90_arr = np.array(oof_q90)
    mae_ret = float(mean_absolute_error(y_ret_true, q50_arr))
    pi_cov = float(np.mean((y_ret_true >= q10_arr) & (y_ret_true <= q90_arr)) * 100.0)

    # Evaluate ensemble of top tree models vs single models
    tree_blend = (
        np.array(oof_preds["xgboost"]) + np.array(oof_preds["lightgbm"]) + np.array(oof_preds["catboost"])
    ) / 3.0
    all_prob_series = dict(oof_preds)
    all_prob_series["tree_ensemble"] = tree_blend.tolist()

    model_results: Dict[str, Dict[str, Any]] = {}
    base_brier = None
    base_auc = None

    for name, probs_list in all_prob_series.items():
        probs = np.clip(np.array(probs_list, dtype=float), 1e-5, 1 - 1e-5)
        preds_bin = (probs >= 0.5).astype(int)
        brier = float(brier_score_loss(y_true, probs))
        ll = float(log_loss(y_true, probs))
        auc = float(roc_auc_score(y_true, probs)) if len(np.unique(y_true)) > 1 else 0.5
        prec = float(precision_score(y_true, preds_bin, zero_division=0))
        rec = float(recall_score(y_true, preds_bin, zero_division=0))
        f1 = float(f1_score(y_true, preds_bin, zero_division=0))
        cal_bins = compute_calibration_bins(y_true, probs, n_bins=5)

        if name == "historical_base_rate":
            base_brier = brier
            base_auc = auc

        model_results[name] = {
            "sample_size": int(len(y_true)),
            "brier_score": round(brier, 4),
            "log_loss": round(ll, 4),
            "roc_auc": round(auc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "calibration_bins": cal_bins,
        }

    # Only adopt ensemble if it strictly beats best single model on Brier score
    single_names = [m for m in model_results.keys() if m not in {"historical_base_rate", "tree_ensemble"}]
    best_single = min(single_names, key=lambda m: model_results[m]["brier_score"])
    ensemble_better = model_results["tree_ensemble"]["brier_score"] < model_results[best_single]["brier_score"]
    winning_model = "tree_ensemble" if ensemble_better else best_single

    winning_probs = np.clip(np.array(all_prob_series[winning_model]), 1e-5, 1 - 1e-5)
    eval_df["pred_prob_positive"] = np.round(winning_probs, 4)
    eval_df["pred_q10_pct"] = np.round(q10_arr, 2)
    eval_df["pred_q50_pct"] = np.round(q50_arr, 2)
    eval_df["pred_q90_pct"] = np.round(q90_arr, 2)
    eval_df["error_pct"] = np.round(eval_df["target_open_return_pct"] - eval_df["pred_q50_pct"], 2)

    # Breakdown slices (yearly, sector, probability buckets)
    eval_df["year"] = eval_df["listing_date"].dt.year.astype(str)
    yearly_perf = []
    for yr, grp in eval_df.groupby("year"):
        yearly_perf.append({
            "year": yr,
            "count": int(len(grp)),
            "actual_positive_rate": round(float(grp["target_is_positive"].mean()), 4),
            "mean_pred_prob": round(float(grp["pred_prob_positive"].mean()), 4),
            "brier_score": round(float(brier_score_loss(grp["target_is_positive"], grp["pred_prob_positive"])), 4),
        })

    sector_perf = []
    for sec, grp in eval_df.groupby("sector"):
        sector_perf.append({
            "sector": sec,
            "count": int(len(grp)),
            "actual_positive_rate": round(float(grp["target_is_positive"].mean()), 4),
            "mean_pred_prob": round(float(grp["pred_prob_positive"].mean()), 4),
        })

    eval_df["prob_bucket"] = pd.cut(
        eval_df["pred_prob_positive"],
        bins=[0.0, 0.35, 0.50, 0.65, 0.80, 1.01],
        labels=["0-35%", "35-50%", "50-65%", "65-80%", "80-100%"],
        include_lowest=True,
    )
    bucket_perf = []
    for bkt, grp in eval_df.groupby("prob_bucket", observed=False):
        if len(grp) == 0:
            continue
        bucket_perf.append({
            "bucket": str(bkt),
            "count": int(len(grp)),
            "predicted_avg_pct": round(float(grp["pred_prob_positive"].mean() * 100.0), 1),
            "actual_positive_pct": round(float(grp["target_is_positive"].mean() * 100.0), 1),
        })

    records_preview = [
        {
            "company_name": row["company_name"],
            "slug": row["slug"],
            "sector": row["sector"],
            "listing_date": row["listing_date"].strftime("%Y-%m-%d"),
            "issue_price": float(row["issue_price"]),
            "actual_listing_open_price": float(row["listing_open_price"]),
            "actual_listing_return_pct": round(float(row["target_open_return_pct"]), 2),
            "predicted_prob_positive_pct": round(float(row["pred_prob_positive"] * 100.0), 1),
            "predicted_interval_low_pct": float(row["pred_q10_pct"]),
            "predicted_expected_return_pct": float(row["pred_q50_pct"]),
            "predicted_interval_high_pct": float(row["pred_q90_pct"]),
            "prediction_error_pct": float(row["error_pct"]),
            "evaluation_type": "chronological_backtest",
        }
        for _, row in eval_df.sort_values("listing_date", ascending=False).head(60).iterrows()
    ]

    drift_report = compute_data_drift(df.iloc[:start_idx], eval_df, active_cols)

    return {
        "winning_model": winning_model,
        "ensemble_adopted": ensemble_better,
        "active_features": active_cols,
        "sample_size_total": int(n),
        "sample_size_unseen_test": int(len(eval_df)),
        "quantile_metrics": {
            "mae_return_pct": round(mae_ret, 2),
            "interval_coverage_80pct": round(pi_cov, 1),
        },
        "baseline_comparison": {
            "baseline_brier": base_brier,
            "winning_brier": model_results[winning_model]["brier_score"],
            "brier_improvement": round((base_brier or 0.0) - model_results[winning_model]["brier_score"], 4),
            "baseline_roc_auc": base_auc,
            "winning_roc_auc": model_results[winning_model]["roc_auc"],
        },
        "models": model_results,
        "yearly_performance": yearly_perf,
        "sector_performance": sector_perf,
        "probability_bucket_analysis": bucket_perf,
        "data_drift": drift_report,
        "historical_records": records_preview,
    }
