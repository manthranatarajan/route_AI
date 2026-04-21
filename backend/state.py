"""
Shared application state — loaded at startup, shared across all routers.
Using a separate module avoids circular imports between main.py and routers.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional


class SessionStats:
    """Accumulates live session metrics for the Impact Panel."""
    def __init__(self):
        self.total_incidents: int = 0
        self.total_time_saved_minutes: float = 0.0
        self.total_autonomous_reroutes: int = 0
        self.total_improvement_pct_sum: float = 0.0
        self.session_start: str = datetime.now().isoformat()

    def record_dispatch(self, time_saved_minutes: float, improvement_pct: float):
        self.total_incidents += 1
        self.total_time_saved_minutes += max(0.0, time_saved_minutes)
        self.total_improvement_pct_sum += improvement_pct

    def record_auto_reroute(self):
        self.total_autonomous_reroutes += 1

    @property
    def avg_improvement_pct(self) -> float:
        if self.total_incidents == 0:
            return 0.0
        return self.total_improvement_pct_sum / self.total_incidents

    def to_dict(self) -> Dict:
        return {
            "total_incidents": self.total_incidents,
            "total_time_saved_minutes": round(self.total_time_saved_minutes, 2),
            "total_autonomous_reroutes": self.total_autonomous_reroutes,
            "avg_improvement_pct": round(self.avg_improvement_pct, 1),
            "session_start": self.session_start,
        }


class AppState:
    # Core services (loaded at startup)
    graph = None
    ml_predictor = None
    hospital_scorer = None

    # Session analytics
    session_stats: SessionStats = SessionStats()

    # Dispatch log — last 10 dispatches (newest first)
    dispatch_log: List[Dict] = []

    # Active incident being autonomously monitored
    active_incident: Optional[Dict] = None       # {lat, lon, original_eta}
    active_destination: Optional[Dict] = None    # {lat, lon, hospital_name, hospital_id}
    active_route_path: Optional[List[int]] = None

    @classmethod
    def record_dispatch(
        cls,
        emergency_type: str,
        priority: str,
        hospital_name: str,
        hospital_id: str,
        eta_minutes: float,
        improvement_pct: float,
        distance_km: float,
        incident_lat: float,
        incident_lon: float,
        dest_lat: float,
        dest_lon: float,
        route_path: Optional[List[int]] = None,
    ):
        """Called by incident router on every successful dispatch."""
        time_saved = 0.0
        if improvement_pct > 0:
            naive_eta = eta_minutes / (1 - improvement_pct / 100) if improvement_pct < 100 else eta_minutes
            time_saved = naive_eta - eta_minutes

        cls.session_stats.record_dispatch(time_saved, improvement_pct)

        entry = {
            "id": str(uuid.uuid4())[:8],
            "timestamp": datetime.now().isoformat(),
            "emergency_type": emergency_type,
            "priority": priority,
            "hospital_name": hospital_name,
            "hospital_id": hospital_id,
            "eta_minutes": round(eta_minutes, 1),
            "improvement_pct": round(improvement_pct, 1),
            "distance_km": round(distance_km, 2),
            "status": "active",
        }
        cls.dispatch_log.insert(0, entry)
        cls.dispatch_log = cls.dispatch_log[:10]   # keep last 10

        # Update active incident for autonomous monitoring
        cls.active_incident = {
            "lat": incident_lat,
            "lon": incident_lon,
            "original_eta": eta_minutes,
            "dispatch_time": datetime.now().isoformat(),
        }
        cls.active_destination = {
            "lat": dest_lat,
            "lon": dest_lon,
            "hospital_name": hospital_name,
            "hospital_id": hospital_id,
        }
        cls.active_route_path = route_path


app_state = AppState()
