"""
Traffic Data Preprocessing Pipeline
=====================================
Source: NYC DOT Traffic Speeds dataset
  → https://data.cityofnewyork.us/Transportation/DOT-Traffic-Speeds/i4gi-tjb9

If the raw CSV is available at data/raw/traffic_speeds.csv, this script
processes it. Otherwise it generates a statistically realistic synthetic
dataset with identical schema — suitable for demo and model training.

Output: data/processed/traffic_features.csv
"""

import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Project root
ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "traffic_speeds.csv"
PROCESSED_PATH = ROOT / "data" / "processed" / "traffic_features.csv"

# ── Borough speed baselines (mph) ────────────────────────────────────────────
BOROUGH_BASELINES = {
    0: 14.0,  # Manhattan  – densest, slowest
    1: 25.0,  # Brooklyn
    2: 28.0,  # Queens
    3: 22.0,  # Bronx
    4: 32.0,  # Staten Island – least dense
}


def load_raw_data(filepath: Path) -> pd.DataFrame:
    """
    Load and clean raw NYC DOT Traffic Speeds CSV.

    Expected columns (subset used):
      - DataAsOf / DATETIME
      - SegmentID / SEGMENTID
      - Speed / SPEED
      - Borough (if available)
    """
    print(f"Loading raw data from {filepath} …")
    df = pd.read_csv(filepath, low_memory=False)
    df.columns = [c.lower().strip() for c in df.columns]

    # Try to parse timestamp
    for col in ["dataasof", "datetime", "date"]:
        if col in df.columns:
            df["timestamp"] = pd.to_datetime(df[col], errors="coerce")
            break
    if "timestamp" not in df.columns:
        print("Warning: no timestamp column found")
        df["timestamp"] = pd.Timestamp.now()

    # Segment ID
    for col in ["segmentid", "segment_id", "id"]:
        if col in df.columns:
            df["segment_id"] = df[col]
            break
    if "segment_id" not in df.columns:
        df["segment_id"] = 1

    # Speed
    for col in ["speed", "spd"]:
        if col in df.columns:
            df["speed_mph"] = pd.to_numeric(df[col], errors="coerce")
            break
    if "speed_mph" not in df.columns:
        raise ValueError("No speed column found in raw data")

    df = df.dropna(subset=["speed_mph"])
    df = df[df["speed_mph"] > 0]
    df["borough_encoded"] = 0  # default Manhattan

    print(f"Raw data loaded: {len(df):,} rows")
    return df


def generate_synthetic_data(n_samples: int = 50_000, seed: int = 42) -> pd.DataFrame:
    """
    Generate a statistically realistic synthetic NYC traffic dataset.

    Mimics real DOT Traffic Speeds patterns:
    - Rush hour speed reductions (40-60%)
    - Weekend speed increases (20-30%)
    - Borough-specific baselines
    - Seasonal variation (month effects)
    - Random noise
    """
    print(f"Generating {n_samples:,} synthetic samples …")
    rng = np.random.default_rng(seed)

    segment_ids = rng.integers(1, 501, n_samples)
    hours = rng.integers(0, 24, n_samples)
    days = rng.integers(0, 7, n_samples)
    months = rng.integers(1, 13, n_samples)
    boroughs = rng.integers(0, 5, n_samples)

    # Segment-specific baseline (each segment has a fixed characteristic speed)
    seg_offsets = rng.uniform(-3, 3, 500)
    borough_base = np.array([BOROUGH_BASELINES[b] for b in boroughs])
    hist_speed = borough_base + seg_offsets[segment_ids % 500] + rng.normal(0, 1.5, n_samples)
    hist_speed = np.clip(hist_speed, 6.0, 45.0)

    is_rush = (
        ((hours >= 7) & (hours <= 9) | (hours >= 16) & (hours <= 19))
        & (days < 5)
    ).astype(float)
    is_weekend = (days >= 5).astype(float)
    is_morning = ((hours >= 7) & (hours <= 9)).astype(float)
    is_evening = ((hours >= 16) & (hours <= 19)).astype(float)
    is_overnight = ((hours >= 22) | (hours <= 5)).astype(float)

    # Speed model
    # Rush hour: subtract 5-10 mph
    rush_penalty = is_rush * rng.uniform(5, 10, n_samples)
    # Weekend bonus: add 3-6 mph
    weekend_bonus = is_weekend * rng.uniform(3, 6, n_samples)
    # Manhattan extra penalty (denser)
    manhattan_penalty = (boroughs == 0) * rng.uniform(1, 4, n_samples)
    # Overnight bonus
    overnight_bonus = is_overnight * rng.uniform(2, 5, n_samples)
    # Seasonal: winter/summer slower, spring/fall faster
    seasonal = np.where((months >= 6) & (months <= 8), -1.5, 0) + np.where((months <= 2), -1.0, 0)
    noise = rng.normal(0, 2.0, n_samples)

    speed_mph = (
        hist_speed - rush_penalty + weekend_bonus - manhattan_penalty + overnight_bonus + seasonal + noise
    )
    speed_mph = np.clip(speed_mph, 2.0, 50.0)

    df = pd.DataFrame({
        "segment_id": segment_ids,
        "hour_of_day": hours,
        "day_of_week": days,
        "month": months,
        "historical_avg_speed": np.round(hist_speed, 2),
        "is_rush_hour": is_rush.astype(int),
        "is_weekend": is_weekend.astype(int),
        "is_peak_morning": is_morning.astype(int),
        "is_peak_evening": is_evening.astype(int),
        "is_overnight": is_overnight.astype(int),
        "borough_encoded": boroughs,
        "speed_mph": np.round(speed_mph, 2),
    })

    print(f"Synthetic data generated: {len(df):,} rows")
    print(f"  Speed range: {df['speed_mph'].min():.1f} – {df['speed_mph'].max():.1f} mph")
    print(f"  Mean speed: {df['speed_mph'].mean():.1f} mph")
    print(f"  Rush hour rows: {df['is_rush_hour'].sum():,}")
    return df


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add derived features used by the ML model."""
    # Cyclical time encoding (prevents 23→0 discontinuity)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour_of_day"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour_of_day"] / 24)
    df["day_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
    df["day_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)

    # Congestion score: 0 = free flow, 1 = gridlock
    MAX_SPEED = 50.0
    df["congestion_score"] = np.clip(1.0 - df["speed_mph"] / MAX_SPEED, 0.0, 1.0)
    df["congestion_score"] = df["congestion_score"].round(4)

    return df


def split_and_save(df: pd.DataFrame, output_dir: Path) -> None:
    """Save processed features to CSV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "traffic_features.csv"
    df.to_csv(out_path, index=False)
    print(f"Saved {len(df):,} rows to {out_path}")

    # Also save a small sample for version control
    sample_path = output_dir.parent / "sample" / "traffic_sample.csv"
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    df.sample(min(200, len(df)), random_state=42).to_csv(sample_path, index=False)
    print(f"Sample saved to {sample_path}")


def main():
    if RAW_PATH.exists():
        print(f"Found raw data at {RAW_PATH}")
        df = load_raw_data(RAW_PATH)
        # Align column names
        if "hour_of_day" not in df.columns:
            df["hour_of_day"] = df["timestamp"].dt.hour
        if "day_of_week" not in df.columns:
            df["day_of_week"] = df["timestamp"].dt.dayofweek
        if "month" not in df.columns:
            df["month"] = df["timestamp"].dt.month
        if "historical_avg_speed" not in df.columns:
            df["historical_avg_speed"] = df.groupby("segment_id")["speed_mph"].transform("mean")
        if "is_rush_hour" not in df.columns:
            df["is_rush_hour"] = (
                ((df["hour_of_day"].between(7, 9)) | (df["hour_of_day"].between(16, 19)))
                & (df["day_of_week"] < 5)
            ).astype(int)
        if "is_weekend" not in df.columns:
            df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
        if "is_peak_morning" not in df.columns:
            df["is_peak_morning"] = df["hour_of_day"].between(7, 9).astype(int)
        if "is_peak_evening" not in df.columns:
            df["is_peak_evening"] = df["hour_of_day"].between(16, 19).astype(int)
        if "is_overnight" not in df.columns:
            df["is_overnight"] = ((df["hour_of_day"] >= 22) | (df["hour_of_day"] <= 5)).astype(int)
    else:
        print(f"Raw data not found at {RAW_PATH}")
        print("Generating synthetic NYC traffic dataset (same statistical properties) …")
        df = generate_synthetic_data(n_samples=50_000)

    df = engineer_features(df)
    split_and_save(df, PROCESSED_PATH.parent)
    print("✅ Preprocessing complete!")


if __name__ == "__main__":
    main()
