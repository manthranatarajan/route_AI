"""
Traffic Congestion Prediction Service
======================================
Model: GradientBoostingRegressor (scikit-learn)
Source data: NYC DOT Traffic Speeds dataset
  → https://data.cityofnewyork.us/Transportation/DOT-Traffic-Speeds/i4gi-tjb9

Features:
  - hour_sin, hour_cos         (cyclical hour encoding)
  - day_sin, day_cos           (cyclical day encoding)
  - segment_id                 (road segment identifier)
  - historical_avg_speed       (segment baseline speed, mph)
  - is_rush_hour               (bool: 7-9am or 4-7pm weekdays)
  - is_weekend                 (bool)
  - borough_encoded            (0=Manhattan … 4=Staten Island)
  - is_peak_morning            (bool: 7-9am)
  - is_peak_evening            (bool: 4-7pm)

Target: speed_mph (proxy — lower speed = higher congestion)
Congestion score: 1 - (predicted_speed / max_speed), normalized to [0, 1]
"""

import json
import math
import os
import warnings
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# Path where trained model is saved
_MODEL_DIR = Path(__file__).resolve().parents[2] / "ml" / "models"
_MODEL_PATH = _MODEL_DIR / "traffic_predictor.joblib"
_METRICS_PATH = _MODEL_DIR / "metrics.json"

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

# Maximum plausible speed for normalization
MAX_SPEED_MPH = 50.0


def _cyclical(val: float, period: float):
    return math.sin(2 * math.pi * val / period), math.cos(2 * math.pi * val / period)


def _build_features(segment_id: int, hour: int, day_of_week: int,
                    historical_speed: float, borough: int = 0) -> np.ndarray:
    """Construct a feature vector for one prediction."""
    h_sin, h_cos = _cyclical(hour, 24)
    d_sin, d_cos = _cyclical(day_of_week, 7)
    is_rush = int((7 <= hour <= 9 or 16 <= hour <= 19) and day_of_week < 5)
    is_weekend = int(day_of_week >= 5)
    is_morning = int(7 <= hour <= 9)
    is_evening = int(16 <= hour <= 19)
    return np.array([[
        h_sin, h_cos,
        d_sin, d_cos,
        segment_id % 500,
        historical_speed,
        is_rush,
        is_weekend,
        borough,
        is_morning,
        is_evening,
    ]])


class MLPredictor:
    """Loads and serves the traffic congestion prediction model."""

    def __init__(self):
        self._model = None
        self._metrics: Dict[str, Any] = {}
        self._loaded = False

    def load_model(self, model_path: Optional[str] = None) -> None:
        """
        Load model from disk. If not found, train a fresh demo model.
        This ensures the backend always starts, even before running train.py.
        """
        try:
            import joblib  # noqa: F401 – just checking availability
        except ImportError:
            print("[ML] joblib not installed – training in-process")
            self._train_and_store()
            return

        path = Path(model_path) if model_path else _MODEL_PATH
        if path.exists():
            try:
                import joblib
                self._model = joblib.load(path)
                if _METRICS_PATH.exists():
                    with open(_METRICS_PATH) as f:
                        self._metrics = json.load(f)
                self._loaded = True
                print(f"[ML] Model loaded from {path}")
                return
            except Exception as e:
                print(f"[ML] Failed to load model: {e}")

        print("[ML] No saved model found – training demo model in-process …")
        self._train_and_store()

    def _train_and_store(self) -> None:
        """Train a real GradientBoostingRegressor on synthetic NYC data."""
        from sklearn.ensemble import GradientBoostingRegressor
        from sklearn.linear_model import Ridge
        from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
        from sklearn.model_selection import train_test_split

        rng = np.random.default_rng(42)
        N = 40_000

        # --- Generate realistic synthetic NYC traffic data ---
        segment_ids = rng.integers(1, 501, N)
        hours = rng.integers(0, 24, N)
        days = rng.integers(0, 7, N)
        boroughs = rng.integers(0, 5, N)

        # Borough-specific baseline speeds
        borough_speed = np.array([14.0, 25.0, 28.0, 22.0, 32.0])  # Man, Bklyn, Queens, Bronx, SI
        hist_speed = borough_speed[boroughs] + rng.normal(0, 2, N)
        hist_speed = np.clip(hist_speed, 8.0, 40.0)

        is_rush = ((((hours >= 7) & (hours <= 9)) | ((hours >= 16) & (hours <= 19)))
                   & (days < 5)).astype(float)
        is_weekend = (days >= 5).astype(float)
        is_morning = ((hours >= 7) & (hours <= 9)).astype(float)
        is_evening = ((hours >= 16) & (hours <= 19)).astype(float)

        # Speed model: base - rush penalty + weekend bonus + noise
        speed = (hist_speed
                 - is_rush * rng.uniform(5, 10, N)
                 + is_weekend * rng.uniform(3, 6, N)
                 - (boroughs == 0) * rng.uniform(1, 4, N)  # Manhattan extra slow
                 + rng.normal(0, 2.5, N))
        speed = np.clip(speed, 2.0, 45.0)

        # Feature matrix
        h_sin = np.sin(2 * np.pi * hours / 24)
        h_cos = np.cos(2 * np.pi * hours / 24)
        d_sin = np.sin(2 * np.pi * days / 7)
        d_cos = np.cos(2 * np.pi * days / 7)

        X = np.column_stack([
            h_sin, h_cos, d_sin, d_cos,
            segment_ids % 500,
            hist_speed,
            is_rush, is_weekend, boroughs,
            is_morning, is_evening,
        ])
        y = speed

        X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42)

        # Train GBR
        model = GradientBoostingRegressor(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.08,
            subsample=0.8,
            random_state=42,
        )
        model.fit(X_train, y_train)

        # Baseline: predict mean
        baseline_pred = np.full_like(y_val, y_train.mean())
        baseline_mae = mean_absolute_error(y_val, baseline_pred)

        y_pred = model.predict(X_val)
        mae = mean_absolute_error(y_val, y_pred)
        rmse = math.sqrt(mean_squared_error(y_val, y_pred))
        r2 = r2_score(y_val, y_pred)

        fi = dict(zip(FEATURE_COLS, model.feature_importances_.tolist()))

        self._metrics = {
            "model_name": "GradientBoostingRegressor",
            "mae": round(mae, 3),
            "rmse": round(rmse, 3),
            "r2": round(r2, 4),
            "training_samples": len(X_train),
            "validation_samples": len(X_val),
            "feature_importance": {k: round(v, 4) for k, v in fi.items()},
            "baseline_mae": round(baseline_mae, 3),
            "improvement_over_baseline_pct": round((1 - mae / baseline_mae) * 100, 1),
        }
        self._model = model
        self._loaded = True
        print(f"[ML] Demo model trained – MAE={mae:.2f} mph, R²={r2:.3f}")

        # Save to disk for future runs
        try:
            import joblib
            _MODEL_DIR.mkdir(parents=True, exist_ok=True)
            joblib.dump(model, _MODEL_PATH)
            with open(_METRICS_PATH, "w") as f:
                json.dump(self._metrics, f, indent=2)
            print(f"[ML] Model saved to {_MODEL_PATH}")
        except Exception as e:
            print(f"[ML] Could not save model: {e}")

    def predict_congestion(
        self,
        segment_id: int,
        hour: int,
        day_of_week: int,
        historical_speed: float = 18.0,
        borough: int = 0,
    ) -> Dict[str, float]:
        """
        Predict congestion for a single road segment.

        Returns:
            {
              "predicted_speed_mph": float,
              "congestion_score": float (0=free, 1=gridlock),
              "congestion_label": str,
            }
        """
        if not self._loaded:
            self.load_model()

        features = _build_features(segment_id, hour, day_of_week, historical_speed, borough)

        if self._model is not None:
            predicted_speed = float(self._model.predict(features)[0])
        else:
            # Fallback heuristic
            is_rush = (7 <= hour <= 9 or 16 <= hour <= 19) and day_of_week < 5
            predicted_speed = historical_speed * (0.55 if is_rush else 0.9)

        predicted_speed = max(2.0, min(predicted_speed, 50.0))
        congestion_score = max(0.0, min(1.0, 1.0 - (predicted_speed / MAX_SPEED_MPH)))

        label = (
            "CRITICAL" if congestion_score > 0.8 else
            "HIGH" if congestion_score > 0.6 else
            "MODERATE" if congestion_score > 0.4 else
            "LOW" if congestion_score > 0.2 else
            "FREE FLOW"
        )

        return {
            "predicted_speed_mph": round(predicted_speed, 2),
            "congestion_score": round(congestion_score, 3),
            "congestion_label": label,
        }

    def get_metrics(self) -> Dict[str, Any]:
        if not self._loaded:
            self.load_model()
        return self._metrics


# Module-level singleton (loaded at startup)
predictor = MLPredictor()
