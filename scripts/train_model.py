"""
Train Traffic Prediction Model
================================
Usage:
    python scripts/train_model.py

Trains GradientBoostingRegressor on processed traffic data.
Saves model to ml/models/traffic_predictor.joblib.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ml"))

from train import main
main()
