"""
Preprocess NYC DOT Traffic Speed Data
======================================
Usage:
    python scripts/preprocess_traffic.py
    python scripts/preprocess_traffic.py --input data/raw/traffic_speeds.csv

Downloads raw NYC DOT traffic data and preprocesses for ML training.
Falls back to synthetic dataset if raw data is unavailable.

Data source: https://data.cityofnewyork.us/Transportation/DOT-Traffic-Speeds/i4gi-tjb9
"""
import argparse
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ml"))

def main():
    parser = argparse.ArgumentParser(description="Preprocess NYC traffic data")
    parser.add_argument("--input", default=None, help="Path to raw CSV (optional)")
    parser.add_argument("--output", default=str(ROOT / "data" / "processed"), help="Output directory")
    args = parser.parse_args()

    from preprocess import main as preprocess_main
    preprocess_main()

if __name__ == "__main__":
    main()
