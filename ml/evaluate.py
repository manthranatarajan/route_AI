"""
Model Evaluation Report
========================
Loads the saved model and runs evaluation on representative test scenarios.
Validates that predictions are sensible for rush hour, off-peak, and weekend conditions.

Run:
    python ml/evaluate.py
"""

import json
import math
import sys
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "ml" / "models" / "traffic_predictor.joblib"
METRICS_PATH = ROOT / "ml" / "models" / "metrics.json"

TEST_SCENARIOS = [
    {"name": "Manhattan Rush Hour (8am Tue)",  "seg": 101, "hour": 8,  "day": 1, "hist_spd": 14.0, "borough": 0, "expect_range": (5,  14)},
    {"name": "Manhattan Midday",                "seg": 101, "hour": 13, "day": 2, "hist_spd": 14.0, "borough": 0, "expect_range": (10, 20)},
    {"name": "Manhattan Late Night",            "seg": 101, "hour": 2,  "day": 3, "hist_spd": 14.0, "borough": 0, "expect_range": (15, 30)},
    {"name": "Manhattan Weekend Afternoon",     "seg": 101, "hour": 15, "day": 6, "hist_spd": 14.0, "borough": 0, "expect_range": (14, 25)},
    {"name": "Brooklyn Rush Hour (5pm Mon)",    "seg": 250, "hour": 17, "day": 0, "hist_spd": 25.0, "borough": 1, "expect_range": (12, 22)},
    {"name": "Queens Off-Peak Saturday",        "seg": 380, "hour": 10, "day": 5, "hist_spd": 28.0, "borough": 2, "expect_range": (22, 35)},
    {"name": "FDR Drive Rush (PM)",             "seg": 72,  "hour": 18, "day": 1, "hist_spd": 35.0, "borough": 0, "expect_range": (8,  20)},
]


def build_feature(seg, hour, day, hist_spd, borough):
    import math
    h_sin = math.sin(2 * math.pi * hour / 24)
    h_cos = math.cos(2 * math.pi * hour / 24)
    d_sin = math.sin(2 * math.pi * day / 7)
    d_cos = math.cos(2 * math.pi * day / 7)
    is_rush = int((7 <= hour <= 9 or 16 <= hour <= 19) and day < 5)
    is_weekend = int(day >= 5)
    is_morning = int(7 <= hour <= 9)
    is_evening = int(16 <= hour <= 19)
    return [h_sin, h_cos, d_sin, d_cos, seg % 500, hist_spd,
            is_rush, is_weekend, borough, is_morning, is_evening]


def main():
    print("=" * 65)
    print("ER Route Optimizer – Model Evaluation Report")
    print("=" * 65)

    if not MODEL_PATH.exists():
        print(f"Model not found at {MODEL_PATH}")
        print("Run 'python ml/train.py' first.")
        sys.exit(1)

    model = joblib.load(MODEL_PATH)
    print(f"Model loaded: {MODEL_PATH.name}\n")

    if METRICS_PATH.exists():
        with open(METRICS_PATH) as f:
            m = json.load(f)
        print("Training Metrics:")
        print(f"  Model:        {m.get('model_name', 'GBR')}")
        print(f"  MAE:          {m.get('mae')} mph")
        print(f"  RMSE:         {m.get('rmse')} mph")
        print(f"  R²:           {m.get('r2')}")
        print(f"  Train samples:{m.get('training_samples', 'N/A'):,}")
        print(f"  vs Baseline:  {m.get('improvement_over_baseline_pct')}% improvement\n")

    print("Scenario Predictions:")
    print("-" * 65)
    all_pass = True
    for sc in TEST_SCENARIOS:
        feats = build_feature(sc["seg"], sc["hour"], sc["day"], sc["hist_spd"], sc["borough"])
        pred = float(model.predict([feats])[0])
        pred = max(2.0, min(50.0, pred))
        congestion = max(0.0, min(1.0, 1.0 - pred / 50.0))
        lo, hi = sc["expect_range"]
        status = "✅" if lo <= pred <= hi else "⚠️ "
        if lo > pred or pred > hi:
            all_pass = False
        print(f"  {status} {sc['name']:<40} {pred:5.1f} mph  congestion={congestion:.2f}  [expected {lo}-{hi}]")

    print("-" * 65)
    if all_pass:
        print("✅ All predictions within expected ranges — model behaviour validated")
    else:
        print("⚠️  Some predictions outside expected ranges — may need retraining with more data")

    print("\nFeature Importance (top 5):")
    if METRICS_PATH.exists():
        fi = m.get("feature_importance", {})
        for i, (feat, imp) in enumerate(list(fi.items())[:5]):
            bar = "▓" * int(imp * 30)
            print(f"  {i+1}. {feat:<25} {imp:.4f}  {bar}")


if __name__ == "__main__":
    main()
