"""
Hospital Scoring and Ranking Engine
=====================================
Computes a composite availability score for each hospital and ranks them
for a given incident location.

Score formula (lower = better):
  final_score = w_load * load_score
              + w_eta  * normalized_eta
              + w_cong * route_congestion_score

Where:
  load_score        = hospital occupancy ratio [0, 1]
  normalized_eta    = eta_minutes / MAX_ETA_MINUTES
  route_cong_score  = ML-predicted congestion on route to hospital [0, 1]

Weights are configurable (defaults: load=0.3, eta=0.5, congestion=0.2).
"""

import json
import math
from pathlib import Path
from typing import Dict, List, Optional

# Built-in NYC hospital data (real coordinates, simulated capacity values)
BUILT_IN_HOSPITALS = [
    {
        "id": "bellevue",
        "name": "Bellevue Hospital Center",
        "lat": 40.7396,
        "lon": -73.9756,
        "borough": "Manhattan",
        "level": "Level I Trauma",
        "total_beds": 844,
        "icu_beds": 68,
        "beds_available": 127,
        "icu_available": 12,
        "current_occupancy_pct": 85.0,
        "load_score": 0.85,
        "er_wait_minutes": 45,
        "specialties": ["Trauma", "Cardiac", "Burn", "Psychiatric"],
    },
    {
        "id": "nyu_langone",
        "name": "NYU Langone Medical Center",
        "lat": 40.7425,
        "lon": -73.9741,
        "borough": "Manhattan",
        "level": "Level I Trauma",
        "total_beds": 878,
        "icu_beds": 92,
        "beds_available": 210,
        "icu_available": 22,
        "current_occupancy_pct": 76.0,
        "load_score": 0.76,
        "er_wait_minutes": 28,
        "specialties": ["Cardiac", "Neurology", "Oncology", "Transplant"],
    },
    {
        "id": "mount_sinai",
        "name": "Mount Sinai Hospital",
        "lat": 40.7900,
        "lon": -73.9526,
        "borough": "Manhattan",
        "level": "Level I Trauma",
        "total_beds": 1134,
        "icu_beds": 115,
        "beds_available": 340,
        "icu_available": 34,
        "current_occupancy_pct": 70.0,
        "load_score": 0.70,
        "er_wait_minutes": 32,
        "specialties": ["Cardiac", "Neurology", "Stroke", "Pediatrics"],
    },
    {
        "id": "weill_cornell",
        "name": "NewYork-Presbyterian / Weill Cornell",
        "lat": 40.7647,
        "lon": -73.9542,
        "borough": "Manhattan",
        "level": "Level I Trauma",
        "total_beds": 862,
        "icu_beds": 98,
        "beds_available": 190,
        "icu_available": 18,
        "current_occupancy_pct": 78.0,
        "load_score": 0.78,
        "er_wait_minutes": 35,
        "specialties": ["Cardiac", "Stroke", "Trauma", "Neurosurgery"],
    },
    {
        "id": "lenox_hill",
        "name": "Lenox Hill Hospital",
        "lat": 40.7729,
        "lon": -73.9570,
        "borough": "Manhattan",
        "level": "Level II Trauma",
        "total_beds": 652,
        "icu_beds": 54,
        "beds_available": 87,
        "icu_available": 6,
        "current_occupancy_pct": 87.0,
        "load_score": 0.87,
        "er_wait_minutes": 55,
        "specialties": ["Orthopedics", "Cardiac", "Neurology"],
    },
    {
        "id": "harlem_hospital",
        "name": "Harlem Hospital Center",
        "lat": 40.8115,
        "lon": -73.9404,
        "borough": "Manhattan",
        "level": "Level I Trauma",
        "total_beds": 286,
        "icu_beds": 28,
        "beds_available": 95,
        "icu_available": 14,
        "current_occupancy_pct": 67.0,
        "load_score": 0.67,
        "er_wait_minutes": 22,
        "specialties": ["Trauma", "Cardiac", "OB-GYN"],
    },
    {
        "id": "kings_county",
        "name": "Kings County Hospital",
        "lat": 40.6553,
        "lon": -73.9440,
        "borough": "Brooklyn",
        "level": "Level I Trauma",
        "total_beds": 627,
        "icu_beds": 62,
        "beds_available": 145,
        "icu_available": 16,
        "current_occupancy_pct": 77.0,
        "load_score": 0.77,
        "er_wait_minutes": 38,
        "specialties": ["Trauma", "Psychiatric", "Burn"],
    },
    {
        "id": "maimonides",
        "name": "Maimonides Medical Center",
        "lat": 40.6349,
        "lon": -73.9997,
        "borough": "Brooklyn",
        "level": "Level II Trauma",
        "total_beds": 711,
        "icu_beds": 70,
        "beds_available": 178,
        "icu_available": 20,
        "current_occupancy_pct": 75.0,
        "load_score": 0.75,
        "er_wait_minutes": 30,
        "specialties": ["Cardiac", "Neurology", "Oncology"],
    },
]

_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "sample" / "hospitals.json"

MAX_ETA_MINUTES = 45.0  # normalization cap


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


class HospitalScorer:
    """Manages hospital data and computes ranked availability scores."""

    DEFAULT_WEIGHTS = {"load": 0.30, "eta": 0.50, "congestion": 0.20}

    def __init__(self):
        self._hospitals: List[Dict] = []
        self._load_hospitals()

    def _load_hospitals(self) -> None:
        if _DATA_PATH.exists():
            try:
                with open(_DATA_PATH) as f:
                    self._hospitals = json.load(f)
                print(f"[HospitalScorer] Loaded {len(self._hospitals)} hospitals from {_DATA_PATH}")
                return
            except Exception as e:
                print(f"[HospitalScorer] Failed to load file: {e}")
        self._hospitals = BUILT_IN_HOSPITALS
        print(f"[HospitalScorer] Using built-in data: {len(self._hospitals)} hospitals")

    def get_all_hospitals(self) -> List[Dict]:
        return list(self._hospitals)

    def update_load(self, hospital_id: str, new_load_score: float) -> bool:
        """Dynamically update a hospital's load score (for simulation)."""
        for h in self._hospitals:
            if h["id"] == hospital_id:
                h["load_score"] = max(0.0, min(1.0, new_load_score))
                h["current_occupancy_pct"] = h["load_score"] * 100
                return True
        return False

    def compute_availability_score(self, hospital: Dict) -> float:
        """Single-hospital availability metric (1 = fully available, 0 = at capacity)."""
        load = hospital.get("load_score", 0.8)
        icu_ratio = hospital.get("icu_available", 0) / max(hospital.get("icu_beds", 1), 1)
        bed_ratio = hospital.get("beds_available", 0) / max(hospital.get("total_beds", 1), 1)
        return round((1.0 - load) * 0.5 + icu_ratio * 0.3 + bed_ratio * 0.2, 3)

    def rank_hospitals(
        self,
        incident_lat: float,
        incident_lon: float,
        weights: Optional[Dict[str, float]] = None,
        ml_predictor=None,
        hour: int = 12,
        day_of_week: int = 1,
    ) -> List[Dict]:
        """
        Rank hospitals for a given incident location.

        Returns list of hospital dicts sorted by final_score ascending (lower=better).
        Each dict gets additional fields: eta_minutes, distance_km, availability_score,
        congestion_score, final_score, rank.
        """
        w = weights or self.DEFAULT_WEIGHTS

        results = []
        for h in self._hospitals:
            h_copy = dict(h)

            # Distance and rough ETA
            dist_km = _haversine_km(incident_lat, incident_lon, h["lat"], h["lon"])
            # Assume ~20 mph average emergency speed (mix of traffic and lights)
            eta_min = (dist_km / (20.0 * 1.609)) * 60.0  # km / (mph * km_per_mile) * 60
            h_copy["distance_km"] = round(dist_km, 2)
            h_copy["eta_minutes"] = round(eta_min, 1)

            # Availability score
            avail = self.compute_availability_score(h)
            h_copy["availability_score"] = avail

            # Congestion score on route to this hospital
            cong = 0.3
            if ml_predictor:
                try:
                    seg_id = abs(hash(h["id"])) % 500
                    pred = ml_predictor.predict_congestion(seg_id, hour, day_of_week, 18.0, 0)
                    cong = pred.get("congestion_score", 0.3)
                except Exception:
                    pass
            h_copy["congestion_score"] = round(cong, 3)

            # Composite score (lower = better hospital choice)
            norm_eta = min(eta_min / MAX_ETA_MINUTES, 1.0)
            final = (
                w.get("load", 0.3) * h["load_score"]
                + w.get("eta", 0.5) * norm_eta
                + w.get("congestion", 0.2) * cong
            )
            h_copy["final_score"] = round(final, 4)
            results.append(h_copy)

        results.sort(key=lambda x: x["final_score"])
        for i, h in enumerate(results):
            h["rank"] = i + 1

        return results


# Module-level singleton
scorer = HospitalScorer()
