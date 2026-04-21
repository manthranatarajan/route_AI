"""
Traffic Simulation Router
=========================
POST /api/simulate/traffic        – ML-driven traffic event (primary endpoint)
POST /api/simulate/traffic-spike  – legacy alias, same ML logic, current-hour default
POST /api/simulate/reset          – reset graph to ML-baseline weights

The old hardcoded severity scale (1.2×–3.5× multiplier) is fully replaced.
Congestion factors now come from the trained GradientBoostingRegressor:
  congestion_factor = base_speed_mph / ml_predicted_speed
This means the time-of-day slider is a genuine ML input, not cosmetic.
"""
from datetime import datetime
from fastapi import APIRouter, HTTPException

from models.schemas import (
    TrafficSpikeRequest, SimulateResponse,
    TrafficEventRequest, TrafficEventResponse,
    RouteSegment,
)
from state import app_state
from services.graph_builder import reset_edge_weights, get_route_coordinates, compute_route_stats
from services.astar_router import astar_search
from services.graph_builder import get_nearest_node
from services.traffic_simulator import simulate_traffic_event

router = APIRouter()

# Fallback destination when not provided by caller (NYU Langone)
_DEFAULT_DEST = {"lat": 40.7425, "lon": -73.9741}


def _run_reroute(G, incident_lat, incident_lon, dest_lat, dest_lon):
    """Run A* before and after weight update, return (pre_stats, post_stats, post_path)."""
    start = get_nearest_node(G, incident_lat, incident_lon)
    end = get_nearest_node(G, dest_lat, dest_lon)

    pre_path, _ = astar_search(G, start, end, "effective_travel_time_s")
    pre_stats = compute_route_stats(G, pre_path) if pre_path else {"eta_minutes": 0, "distance_km": 0}
    return start, end, pre_path, pre_stats


# ── Primary ML-driven endpoint ────────────────────────────────────────────────

@router.post("/traffic", response_model=TrafficEventResponse)
async def simulate_traffic_event_endpoint(request: TrafficEventRequest):
    """
    ML-driven traffic event simulation.

    1. Queries GradientBoostingRegressor for each affected edge at the given hour/day
    2. congestion_factor = base_speed / predicted_speed  (1.0 – 4.0)
    3. Updates edge weights, reruns A*, compares before/after ETA
    """
    if app_state.graph is None:
        raise HTTPException(status_code=503, detail="Road graph not loaded")

    G = app_state.graph
    ml = app_state.ml_predictor

    incident_lat = request.incident_lat or 40.7580
    incident_lon = request.incident_lon or -73.9855
    dest_lat = request.destination_lat or _DEFAULT_DEST["lat"]
    dest_lon = request.destination_lon or _DEFAULT_DEST["lon"]

    # A* BEFORE spike
    start, end, pre_path, pre_stats = _run_reroute(G, incident_lat, incident_lon, dest_lat, dest_lon)
    pre_eta = pre_stats["eta_minutes"]

    # Apply ML-driven congestion
    sim = simulate_traffic_event(
        G, ml,
        center_lat=request.lat,
        center_lon=request.lon,
        radius_km=request.radius_km,
        hour=request.time_of_day,
        day_of_week=request.day_of_week,
    )

    # A* AFTER spike
    post_path, _ = astar_search(G, start, end, "effective_travel_time_s")
    post_stats = compute_route_stats(G, post_path) if post_path else {"eta_minutes": pre_eta, "distance_km": 0}
    post_eta = post_stats["eta_minutes"]

    post_coords = get_route_coordinates(G, post_path) if post_path else []
    rerouted_segment = RouteSegment(
        coordinates=post_coords,
        eta_minutes=round(post_eta, 2),
        congestion_score=min(1.0, (sim["avg_congestion_factor"] - 1.0) / 3.0),
        distance_km=round(post_stats["distance_km"], 2),
        node_count=len(post_path) if post_path else 0,
    )

    reroute_triggered = post_path != pre_path
    time_saved = pre_eta - post_eta  # negative = new route takes longer (expected)
    eta_delta = post_eta - pre_eta

    hour_label = _hour_label(request.time_of_day)
    avg_f = sim["avg_congestion_factor"]
    alert = (
        f"{sim['severity_label']} at {hour_label}. "
        f"ML predicted avg {avg_f:.1f}× slowdown across {sim['affected_edges']} segments. "
        f"{'New route found — ' + str(abs(round(time_saved, 1))) + ' min ' + ('saved' if time_saved > 0 else 'added') + '.' if reroute_triggered else 'Original route remains optimal.'}"
    )

    return TrafficEventResponse(
        affected_edges=sim["affected_edges"],
        avg_congestion_factor=sim["avg_congestion_factor"],
        severity_label=sim["severity_label"],
        reroute_triggered=reroute_triggered,
        original_eta_minutes=round(pre_eta, 2),
        new_eta_minutes=round(post_eta, 2),
        eta_delta=round(eta_delta, 2),
        time_saved_minutes=round(time_saved, 2),
        new_route=rerouted_segment,
        alert_message=alert,
        spike_location={"lat": request.lat, "lon": request.lon, "radius_km": request.radius_km},
        hour_simulated=request.time_of_day,
        day_of_week=request.day_of_week,
    )


# ── Legacy endpoint — same ML logic, defaults to current clock hour ───────────

@router.post("/traffic-spike", response_model=SimulateResponse)
async def simulate_traffic_spike(request: TrafficSpikeRequest):
    """
    Legacy endpoint kept for backward compatibility.
    Now uses ML-driven congestion (ignores the old 'severity' int field).
    Defaults to current system hour so existing calls still work.
    """
    if app_state.graph is None:
        raise HTTPException(status_code=503, detail="Road graph not loaded")

    G = app_state.graph
    ml = app_state.ml_predictor
    now = datetime.now()

    incident_lat = request.incident_lat or 40.7580
    incident_lon = request.incident_lon or -73.9855

    start, end, pre_path, pre_stats = _run_reroute(
        G, incident_lat, incident_lon,
        _DEFAULT_DEST["lat"], _DEFAULT_DEST["lon"],
    )
    pre_eta = pre_stats["eta_minutes"]

    sim = simulate_traffic_event(
        G, ml,
        center_lat=request.lat,
        center_lon=request.lon,
        radius_km=request.radius_km,
        hour=now.hour,
        day_of_week=now.weekday(),
    )

    post_path, _ = astar_search(G, start, end, "effective_travel_time_s")
    post_stats = compute_route_stats(G, post_path) if post_path else {"eta_minutes": pre_eta, "distance_km": 0}
    post_eta = post_stats["eta_minutes"]

    post_coords = get_route_coordinates(G, post_path) if post_path else []
    rerouted_segment = RouteSegment(
        coordinates=post_coords,
        eta_minutes=round(post_eta, 2),
        congestion_score=min(1.0, (sim["avg_congestion_factor"] - 1.0) / 3.0),
        distance_km=round(post_stats["distance_km"], 2),
        node_count=len(post_path) if post_path else 0,
    )

    reroute_triggered = post_path != pre_path
    time_saved = pre_eta - post_eta
    avg_f = sim["avg_congestion_factor"]

    alert = (
        f"{sim['severity_label']} detected. "
        f"ML avg {avg_f:.1f}× congestion on {sim['affected_edges']} segments. "
        f"{'Reroute computed.' if reroute_triggered else 'Original route optimal.'}"
    )

    return SimulateResponse(
        affected_edges=sim["affected_edges"],
        congestion_multiplier=round(avg_f, 2),
        reroute_triggered=reroute_triggered,
        original_eta_minutes=round(pre_eta, 2),
        new_eta_minutes=round(post_eta, 2),
        time_saved_minutes=round(time_saved, 2),
        new_route=rerouted_segment,
        alert_message=alert,
        spike_location={"lat": request.lat, "lon": request.lon, "radius_km": request.radius_km},
    )


# ── Reset ─────────────────────────────────────────────────────────────────────

@router.post("/reset")
async def reset_simulation():
    """Reset all edge weights to ML-baseline (clears simulated congestion)."""
    if app_state.graph is None:
        raise HTTPException(status_code=503, detail="Road graph not loaded")
    reset_edge_weights(app_state.graph)
    return {"status": "reset", "message": "All congestion multipliers reset to baseline"}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _hour_label(h: int) -> str:
    if h == 0:
        return "12 AM"
    if h < 12:
        return f"{h} AM"
    if h == 12:
        return "12 PM"
    return f"{h - 12} PM"
