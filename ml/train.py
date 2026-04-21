"""
ML Model Training: Traffic Congestion Prediction
=================================================
Model: GradientBoostingRegressor (scikit-learn)
Source: NYC DOT Traffic Speeds – https://data.cityofnewyork.us/Transportation/DOT-Traffic-Speeds/i4gi-tjb9

Target variable: speed_mph (lower = more congested)
Features: cyclical time encoding, segment ID, historical speed, rush hour flags

Run:
    python ml/train.py

Output:
    ml/models/traffic_predictor.joblib   – trained model artifact
    ml/models/metrics.json               – evaluation metrics
"""

import json
import math
import sys
import time
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "processed" / "traffic_features.csv"
MODEL_DIR = ROOT / "ml" / "models"
MODEL_PATH = MODEL_DIR / "traffic_predictor.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"

FEATURE_COLS = [
    "hour_sin", "hour_cos",
    "day_sin", "day_cos",
    "segment_id",
    "historical_avg_speed",
    "is_rush_hour",
    "is_weekend",
    "borough_encoded",
    "is_peak_morning",
    "is_peak_evening",
]
TARGET = "speed_mph"


def load_or_generate_data() -> pd.DataFrame:
    """Load processed features; if not found, run preprocessing first."""
    if DATA_PATH.exists():
        print(f"Loading processed data from {DATA_PATH} …")
        df = pd.read_csv(DATA_PATH)
        print(f"  Loaded {len(df):,} rows, {len(df.columns)} columns")
        return df

    print("Processed data not found. Running preprocessing …")
    sys.path.insert(0, str(ROOT / "ml"))
    from preprocess import generate_synthetic_data, engineer_features, split_and_save
    df = generate_synthetic_data(50_000)
    df = engineer_features(df)
    split_and_save(df, DATA_PATH.parent)
    return df


def train(df: pd.DataFrame) -> dict:
    """Train GradientBoostingRegressor and return metrics dict."""
    # Validate required columns
    missing = [c for c in FEATURE_COLS + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    X = df[FEATURE_COLS].values
    y = df[TARGET].values

    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.20, random_state=42, shuffle=True
    )

    print(f"\nTraining set: {len(X_train):,} samples")
    print(f"Validation set: {len(X_val):,} samples")
    print(f"Target mean: {y_train.mean():.2f} mph, std: {y_train.std():.2f} mph\n")

    # ── Baseline: predict mean ──────────────────────────────────────────────
    baseline_pred = np.full_like(y_val, y_train.mean())
    baseline_mae = mean_absolute_error(y_val, baseline_pred)
    print(f"Baseline (mean) MAE: {baseline_mae:.3f} mph")

    # ── Linear baseline ────────────────────────────────────────────────────
    lr = Ridge(alpha=1.0)
    lr.fit(X_train, y_train)
    lr_pred = lr.predict(X_val)
    lr_mae = mean_absolute_error(y_val, lr_pred)
    print(f"Linear baseline MAE: {lr_mae:.3f} mph")

    # ── GradientBoostingRegressor ──────────────────────────────────────────
    print("\nTraining GradientBoostingRegressor …")
    t0 = time.time()

    gbr = GradientBoostingRegressor(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.07,
        subsample=0.8,
        min_samples_leaf=20,
        max_features=0.8,
        random_state=42,
        verbose=0,
    )
    gbr.fit(X_train, y_train)
    elapsed = time.time() - t0
    print(f"Training complete in {elapsed:.1f}s")

    # ── Evaluation ────────────────────────────────────────────────────────
    y_pred = gbr.predict(X_val)
    mae = mean_absolute_error(y_val, y_pred)
    rmse = math.sqrt(mean_squared_error(y_val, y_pred))
    r2 = r2_score(y_val, y_pred)

    print(f"\n{'='*50}")
    print(f"GradientBoostingRegressor Results")
    print(f"{'='*50}")
    print(f"  MAE:  {mae:.3f} mph  (baseline: {baseline_mae:.3f})")
    print(f"  RMSE: {rmse:.3f} mph")
    print(f"  R²:   {r2:.4f}")
    print(f"  Improvement over mean baseline: {(1 - mae/baseline_mae)*100:.1f}%")

    # ── Feature importance ────────────────────────────────────────────────
    fi = dict(zip(FEATURE_COLS, gbr.feature_importances_.tolist()))
    fi_sorted = dict(sorted(fi.items(), key=lambda x: x[1], reverse=True))
    print(f"\nFeature Importance:")
    for feat, imp in fi_sorted.items():
        bar = "█" * int(imp * 40)
        print(f"  {feat:<25} {imp:.4f} {bar}")

    metrics = {
        "model_name": "GradientBoostingRegressor",
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "training_samples": int(len(X_train)),
        "validation_samples": int(len(X_val)),
        "feature_importance": {k: round(v, 4) for k, v in fi_sorted.items()},
        "baseline_mae": round(baseline_mae, 4),
        "linear_baseline_mae": round(lr_mae, 4),
        "improvement_over_baseline_pct": round((1 - mae / baseline_mae) * 100, 2),
        "training_time_s": round(elapsed, 2),
        "hyperparameters": {
            "n_estimators": 200,
            "max_depth": 4,
            "learning_rate": 0.07,
            "subsample": 0.8,
        },
    }

    return gbr, metrics


def save_artifacts(model, metrics: dict) -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print(f"\nModel saved to {MODEL_PATH}")
    with open(METRICS_PATH, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"Metrics saved to {METRICS_PATH}")


def main():
    print("=" * 60)
    print("ER Route Optimizer – Traffic Prediction Model Training")
    print("=" * 60)

    df = load_or_generate_data()
    model, metrics = train(df)
    save_artifacts(model, metrics)

    print("\n✅ Training complete!")
    print(f"   Model: {metrics['model_name']}")
    print(f"   MAE:   {metrics['mae']} mph")
    print(f"   R²:    {metrics['r2']}")
    print(f"   {metrics['improvement_over_baseline_pct']}% better than naive baseline")


if __name__ == "__main__":
    main()
