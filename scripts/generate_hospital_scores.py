"""
Generate Hospital Load Scores
================================
Usage:
    python scripts/generate_hospital_scores.py

Processes HHS hospital utilization data and generates availability scores.
Falls back to built-in synthetic data for demo.

Data source: https://public-data-hub-dhhs.hub.arcgis.com/pages/Hospital%20Utilization
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))


def main():
    from services.hospital_scorer import BUILT_IN_HOSPITALS, HospitalScorer

    scorer = HospitalScorer()
    hospitals = scorer.get_all_hospitals()

    print(f"Hospital data loaded: {len(hospitals)} hospitals\n")
    print(f"{'Name':<45} {'Borough':<12} {'Load':<8} {'Beds Avail':<12} {'ICU Avail'}")
    print("-" * 90)
    for h in hospitals:
        avail = scorer.compute_availability_score(h)
        print(f"{h['name']:<45} {h['borough']:<12} {h['load_score']:<8.2f} {h['beds_available']:<12} {h['icu_available']}")

    # Save updated scores
    out_path = ROOT / "data" / "sample" / "hospital_scores.json"
    scored = []
    for h in hospitals:
        h_copy = dict(h)
        h_copy["availability_score"] = scorer.compute_availability_score(h)
        scored.append(h_copy)

    with open(out_path, "w") as f:
        json.dump(scored, f, indent=2)
    print(f"\nScores saved to {out_path}")


if __name__ == "__main__":
    main()
