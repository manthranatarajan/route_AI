"""
Autonomous Rerouting Agent Router
===================================
GET /api/agent/status  – poll for autonomous reroute checks (frontend calls every 20s)
GET /api/agent/stats   – session stats + dispatch log
POST /api/agent/reset  – clear session stats (new session)

The agent monitors the currently active route. On each poll it:
  1. Re-runs ML congestion with current clock hour
  2. Re-runs A* from incident to hospital
  3. If new ETA > original ETA × 1.15 → signals a reroute is needed
  4. Increments the autonomous reroute counter in session stats
  5. Returns the new route coordinates for the frontend to display

The frontend polls /api/agent/status every 20 seconds when an incident is active.
No WebSockets needed — polling is sufficient for a dispatch cycle.
"""
from datetime import datetime
from fastapi import APIRouter, HTTPException

from models.schemas import AgentStatusResponse, SessionStatsResponse, DispatchLogEntry, RouteSegment
from state import app_state
from services.astar_router import _apply_ml_congestion, astar_search
from services.graph_builder import get_nearest_node, get_route_coordinates, compute_route_stats

router = APIRouter()

# Degrade threshold: trigger autonomous reroute if ETA worsens by more than this
_REROUTE_THRESHOLD_PCT = 15.0


@router.get("/status", response_model=AgentStatusResponse)
async def agent_status():
    """
    Autonomous monitoring check. Call every 20 seconds when an incident is active.

    Returns reroute_needed=True and new_route if congestion has worsened enough
    to justify changing the active ambulance's path.
    """
    if app_state.graph is None:
        raise HTTPException(status_code=503, detail="Graph not loaded")

    if app_state.active_incident is None or app_state.active_destination is None:
        return AgentStatusResponse(status="idle", reroute_needed=False)

    G = app_state.graph
    ml = app_state.ml_predictor
    now = datetime.now()

    # Re-apply ML congestion at current hour (skips spiked edges)
    try:
        _apply_ml_congestion(G, ml, now.hour, now.weekday())
    except Exception:
        pass  # Proceed with existing weights if ML update fails

    start = get_nearest_node(G, app_state.active_incident["lat"], app_state.active_incident["lon"])
    end = get_nearest_node(G, app_state.active_destination["lat"], app_state.active_destination["lon"])

    new_path, _ = astar_search(G, start, end, "effective_travel_time_s")
    if not new_path:
        return AgentStatusResponse(
            status="monitoring",
            reroute_needed=False,
            original_eta=app_state.active_incident.get("original_eta"),
            monitoring_since=app_state.active_incident.get("dispatch_time"),
        )

    new_stats = compute_route_stats(G, new_path, "effective_travel_time_s")
    current_eta = new_stats["eta_minutes"]
    original_eta = app_state.active_incident.get("original_eta", current_eta)

    degradation_pct = ((current_eta - original_eta) / original_eta * 100) if original_eta > 0 else 0.0
    path_changed = (new_path != app_state.active_route_path)
    reroute_needed = degradation_pct >= _REROUTE_THRESHOLD_PCT and path_changed

    new_route_segment = None
    reason = None

    if reroute_needed:
        app_state.session_stats.record_auto_reroute()
        app_state.active_route_path = new_path
        coords = get_route_coordinates(G, new_path)
        new_route_segment = RouteSegment(
            coordinates=coords,
            eta_minutes=round(current_eta, 2),
            congestion_score=min(1.0, degradation_pct / 100),
            distance_km=round(new_stats["distance_km"], 2),
            node_count=len(new_path),
        )
        reason = (
            f"ETA degraded {degradation_pct:.1f}% since dispatch "
            f"({original_eta:.1f} → {current_eta:.1f} min). "
            f"New route avoids congestion."
        )

    return AgentStatusResponse(
        status="reroute_triggered" if reroute_needed else "monitoring",
        reroute_needed=reroute_needed,
        current_eta=round(current_eta, 2),
        original_eta=round(original_eta, 2),
        degradation_pct=round(degradation_pct, 1),
        new_route=new_route_segment,
        reason=reason,
        monitoring_since=app_state.active_incident.get("dispatch_time"),
    )


@router.get("/stats", response_model=SessionStatsResponse)
async def session_stats():
    """Current session impact metrics and recent dispatch log."""
    stats = app_state.session_stats.to_dict()
    log = [DispatchLogEntry(**entry) for entry in app_state.dispatch_log]
    return SessionStatsResponse(**stats, dispatch_log=log)


@router.post("/reset")
async def reset_session():
    """Reset session stats (start a new session without restarting the server)."""
    from state import SessionStats
    app_state.session_stats = SessionStats()
    app_state.dispatch_log = []
    app_state.active_incident = None
    app_state.active_destination = None
    app_state.active_route_path = None
    return {"status": "reset", "message": "Session stats cleared"}
