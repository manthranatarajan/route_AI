"""
Hospital Management Router
GET /api/hospitals/         – list all hospitals
GET /api/hospitals/rank     – rank hospitals for an incident location
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Query

from models.schemas import HospitalRankResponse
from state import app_state

router = APIRouter()


@router.get("/")
async def list_hospitals():
    """Return all hospitals with current load data."""
    hospitals = app_state.hospital_scorer.get_all_hospitals()
    return {"hospitals": hospitals, "count": len(hospitals)}


@router.get("/rank", response_model=HospitalRankResponse)
async def rank_hospitals(
    incident_lat: float = Query(..., description="Incident latitude"),
    incident_lon: float = Query(..., description="Incident longitude"),
    w_load: float = Query(0.30, description="Weight for hospital load score"),
    w_eta: float = Query(0.50, description="Weight for ETA"),
    w_congestion: float = Query(0.20, description="Weight for route congestion"),
    hour: Optional[int] = Query(None, description="Hour override for prediction"),
    day: Optional[int] = Query(None, description="Day of week override"),
):
    """
    Rank all hospitals for a given incident location.
    Returns sorted list with composite scores.
    """
    h = hour if hour is not None else datetime.now().hour
    d = day if day is not None else datetime.now().weekday()

    weights = {"load": w_load, "eta": w_eta, "congestion": w_congestion}
    ranked = app_state.hospital_scorer.rank_hospitals(
        incident_lat, incident_lon,
        weights=weights,
        ml_predictor=app_state.ml_predictor,
        hour=h,
        day_of_week=d,
    )

    return HospitalRankResponse(
        hospitals=ranked,
        scoring_weights=weights,
        incident_location={"lat": incident_lat, "lon": incident_lon},
    )


@router.patch("/{hospital_id}/load")
async def update_hospital_load(hospital_id: str, load_score: float):
    """Simulate change in hospital capacity (for demo scenarios)."""
    success = app_state.hospital_scorer.update_load(hospital_id, load_score)
    if not success:
        return {"error": f"Hospital '{hospital_id}' not found"}
    return {"status": "updated", "hospital_id": hospital_id, "new_load_score": load_score}
