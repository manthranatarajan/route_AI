"""
Pydantic schemas for ER Route Optimizer API.
All request/response models with validation.
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum


class ResponseMode(str, Enum):
    ambulance = "ambulance"
    fire = "fire"


class EmergencyType(str, Enum):
    cardiac = "Cardiac Arrest"
    trauma = "Trauma"
    fire = "Fire"
    accident = "Multi-vehicle Accident"
    stroke = "Stroke"
    other = "Other"


class PriorityLevel(str, Enum):
    critical = "CRITICAL"
    high = "HIGH"
    medium = "MEDIUM"


class IncidentRequest(BaseModel):
    lat: float = Field(..., ge=40.4, le=41.0, description="Incident latitude (NYC bounds)")
    lon: float = Field(..., ge=-74.3, le=-73.7, description="Incident longitude (NYC bounds)")
    type: ResponseMode = ResponseMode.ambulance
    emergency_type: EmergencyType = EmergencyType.cardiac
    priority: PriorityLevel = PriorityLevel.critical
    timestamp_hour: Optional[int] = Field(None, ge=0, le=23)
    timestamp_day: Optional[int] = Field(None, ge=0, le=6)


class Hospital(BaseModel):
    id: str
    name: str
    lat: float
    lon: float
    borough: str
    level: str
    total_beds: int
    icu_beds: int
    beds_available: int
    icu_available: int
    current_occupancy_pct: float
    load_score: float = Field(..., ge=0.0, le=1.0, description="0=empty, 1=full")
    er_wait_minutes: int
    specialties: List[str]
    # Computed during ranking
    eta_minutes: Optional[float] = None
    distance_km: Optional[float] = None
    availability_score: Optional[float] = None
    congestion_score: Optional[float] = None
    final_score: Optional[float] = None
    rank: Optional[int] = None


class RouteCoordinate(BaseModel):
    lat: float
    lon: float


class RouteSegment(BaseModel):
    coordinates: List[List[float]]  # [[lat, lon], ...]
    eta_minutes: float
    congestion_score: float
    distance_km: float
    node_count: int


class RouteMetrics(BaseModel):
    static_dijkstra_eta: float
    ai_astar_eta: float
    rerouted_eta: Optional[float] = None
    improvement_pct: float
    reroute_improvement_pct: Optional[float] = None
    decision_latency_ms: float
    congestion_score: float
    route_distance_km: float
    algorithm: str = "A* (geodesic heuristic)"


class DispatchSummary(BaseModel):
    turn_by_turn: List[str]
    google_maps_url: str
    hospital_address: str
    incident_coords: str
    destination: str


class RouteResponse(BaseModel):
    incident: Dict[str, Any]
    hospital: Optional[Hospital] = None
    ranked_hospitals: Optional[List[Hospital]] = None
    original_route: Optional[RouteSegment] = None   # Dijkstra baseline
    optimized_route: Optional[RouteSegment] = None  # A* optimized
    rerouted_route: Optional[RouteSegment] = None   # Post-spike reroute
    metrics: RouteMetrics
    dispatch_summary: Optional[DispatchSummary] = None
    status: str = "success"
    message: str = ""


class TrafficSpikeRequest(BaseModel):
    lat: float = Field(..., description="Center of traffic spike")
    lon: float = Field(..., description="Center of traffic spike")
    radius_km: float = Field(0.5, ge=0.1, le=5.0)
    severity: int = Field(7, ge=1, le=10, description="1=minor slowdown, 10=full closure")
    incident_lat: Optional[float] = None
    incident_lon: Optional[float] = None


class TrafficEventRequest(BaseModel):
    """New ML-driven traffic event endpoint — replaces hardcoded severity scale."""
    lat: float = Field(..., description="Event epicenter latitude")
    lon: float = Field(..., description="Event epicenter longitude")
    time_of_day: int = Field(17, ge=0, le=23, description="Simulated hour (0–23) from UI slider")
    day_of_week: int = Field(2, ge=0, le=6, description="0=Mon … 6=Sun; 2=Wed default")
    radius_km: float = Field(0.5, ge=0.1, le=3.0, description="Affected zone radius")
    incident_lat: Optional[float] = None
    incident_lon: Optional[float] = None
    destination_lat: Optional[float] = None
    destination_lon: Optional[float] = None


class SimulateResponse(BaseModel):
    affected_edges: int
    congestion_multiplier: float
    reroute_triggered: bool
    original_eta_minutes: float
    new_eta_minutes: float
    time_saved_minutes: float
    new_route: Optional[RouteSegment] = None
    alert_message: str
    spike_location: Dict[str, float]


class TrafficEventResponse(BaseModel):
    """Response from the ML-driven /api/simulate/traffic endpoint."""
    affected_edges: int
    avg_congestion_factor: float
    severity_label: str
    reroute_triggered: bool
    original_eta_minutes: float
    new_eta_minutes: float
    eta_delta: float
    time_saved_minutes: float
    new_route: Optional[RouteSegment] = None
    alert_message: str
    spike_location: Dict[str, float]
    hour_simulated: int
    day_of_week: int


# ── NLP Incident Parsing ──────────────────────────────────────────────────────

class ParseIncidentRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=500,
                      description="Free-text dispatcher description of the incident")


class ParseIncidentResponse(BaseModel):
    location_description: str
    emergency_type: str
    priority: str
    response_type: str
    lat: float
    lon: float
    confidence: float        # 0–1
    patient_info: str
    parsed_by: str           # "llm" | "keyword"


# ── Autonomous Agent ──────────────────────────────────────────────────────────

class AgentStatusResponse(BaseModel):
    status: str              # "idle" | "monitoring" | "reroute_triggered"
    reroute_needed: bool
    current_eta: Optional[float] = None
    original_eta: Optional[float] = None
    degradation_pct: Optional[float] = None
    new_route: Optional[RouteSegment] = None
    reason: Optional[str] = None
    monitoring_since: Optional[str] = None


# ── Session Stats + Dispatch Log ──────────────────────────────────────────────

class DispatchLogEntry(BaseModel):
    id: str
    timestamp: str
    emergency_type: str
    priority: str
    hospital_name: str
    hospital_id: str
    eta_minutes: float
    improvement_pct: float
    distance_km: float
    status: str


class SessionStatsResponse(BaseModel):
    total_incidents: int
    total_time_saved_minutes: float
    total_autonomous_reroutes: int
    avg_improvement_pct: float
    session_start: str
    dispatch_log: List[DispatchLogEntry]


class ModelMetrics(BaseModel):
    model_name: str = "GradientBoostingRegressor"
    mae: float
    rmse: float
    r2: float
    training_samples: int
    validation_samples: int
    feature_importance: Dict[str, float]
    baseline_mae: float
    improvement_over_baseline_pct: float


class HospitalRankResponse(BaseModel):
    hospitals: List[Hospital]
    scoring_weights: Dict[str, float]
    incident_location: Dict[str, float]


class DemoScenario(BaseModel):
    id: str
    name: str
    description: str
    incident_lat: float
    incident_lon: float
    incident_type: ResponseMode
    emergency_type: str
    priority: str
    timestamp_hour: int
    timestamp_day: int
    expected_congestion: str
    narrative: str
