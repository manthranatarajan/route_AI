export type LatLon = { lat: number; lon: number };
export type Coordinate = [number, number]; // [lat, lon]

export type ResponseMode = 'ambulance' | 'fire';
export type EmergencyType = 'Cardiac Arrest' | 'Trauma' | 'Fire' | 'Multi-vehicle Accident' | 'Stroke' | 'Other';
export type PriorityLevel = 'CRITICAL' | 'HIGH' | 'MEDIUM';

export interface Hospital {
  id: string;
  name: string;
  lat: number;
  lon: number;
  borough: string;
  level: string;
  total_beds: number;
  icu_beds: number;
  beds_available: number;
  icu_available: number;
  current_occupancy_pct: number;
  load_score: number;
  er_wait_minutes: number;
  specialties: string[];
  // Computed during ranking
  eta_minutes?: number;
  distance_km?: number;
  availability_score?: number;
  congestion_score?: number;
  final_score?: number;
  rank?: number;
}

export interface RouteSegment {
  coordinates: Coordinate[];
  eta_minutes: number;
  congestion_score: number;
  distance_km: number;
  node_count: number;
}

export interface RouteMetrics {
  static_dijkstra_eta: number;
  ai_astar_eta: number;
  rerouted_eta?: number;
  improvement_pct: number;
  reroute_improvement_pct?: number;
  decision_latency_ms: number;
  congestion_score: number;
  route_distance_km: number;
  algorithm?: string;
}

export interface DispatchSummary {
  turn_by_turn: string[];
  google_maps_url: string;
  hospital_address: string;
  incident_coords: string;
  destination: string;
}

export interface RouteResponse {
  incident: {
    lat: number;
    lon: number;
    type: ResponseMode;
    emergency_type: EmergencyType;
    priority: PriorityLevel;
  };
  hospital: Hospital | null;
  ranked_hospitals: Hospital[];
  original_route: RouteSegment | null;  // Dijkstra baseline
  optimized_route: RouteSegment | null; // A* optimized
  rerouted_route?: RouteSegment | null; // Post-spike
  metrics: RouteMetrics;
  dispatch_summary?: DispatchSummary | null;
  status: string;
  message: string;
}

export interface IncidentRequest {
  lat: number;
  lon: number;
  type: ResponseMode;
  emergency_type?: EmergencyType;
  priority?: PriorityLevel;
  timestamp_hour?: number;
  timestamp_day?: number;
}

export interface TrafficSpikeRequest {
  lat: number;
  lon: number;
  radius_km?: number;
  severity?: number;
  incident_lat?: number;
  incident_lon?: number;
}

export interface TrafficEventRequest {
  lat: number;
  lon: number;
  time_of_day: number;
  day_of_week: number;
  radius_km?: number;
  incident_lat?: number;
  incident_lon?: number;
  destination_lat?: number;
  destination_lon?: number;
}

export interface SimulateResponse {
  affected_edges: number;
  congestion_multiplier: number;
  reroute_triggered: boolean;
  original_eta_minutes: number;
  new_eta_minutes: number;
  time_saved_minutes: number;
  new_route: RouteSegment | null;
  alert_message: string;
  spike_location: { lat: number; lon: number; radius_km: number };
}

export interface TrafficEventResponse {
  affected_edges: number;
  avg_congestion_factor: number;
  severity_label: string;
  reroute_triggered: boolean;
  original_eta_minutes: number;
  new_eta_minutes: number;
  eta_delta: number;
  time_saved_minutes: number;
  new_route: RouteSegment | null;
  alert_message: string;
  spike_location: { lat: number; lon: number; radius_km: number };
  hour_simulated: number;
  day_of_week: number;
}

export interface ModelMetrics {
  model_name: string;
  mae: number;
  rmse: number;
  r2: number;
  training_samples: number;
  validation_samples: number;
  feature_importance: Record<string, number>;
  baseline_mae: number;
  improvement_over_baseline_pct: number;
}

export interface DemoScenario {
  id: string;
  name: string;
  description: string;
  incident_lat: number;
  incident_lon: number;
  incident_type: ResponseMode;
  emergency_type: string;
  priority: string;
  timestamp_hour: number;
  timestamp_day: number;
  expected_congestion: string;
  narrative: string;
}

export type AlertState = {
  visible: boolean;
  type: 'reroute' | 'spike' | 'success' | null;
  title: string;
  message: string;
  timeSaved?: number;
};

// ── NLP Parser ────────────────────────────────────────────────────────────────

export interface ParseIncidentResponse {
  location_description: string;
  emergency_type: string;
  priority: string;
  response_type: string;
  lat: number;
  lon: number;
  confidence: number;
  patient_info: string;
  parsed_by: 'llm' | 'keyword';
}

// ── Autonomous Agent ──────────────────────────────────────────────────────────

export interface AgentStatus {
  status: 'idle' | 'monitoring' | 'reroute_triggered';
  reroute_needed: boolean;
  current_eta?: number;
  original_eta?: number;
  degradation_pct?: number;
  new_route?: RouteSegment | null;
  reason?: string | null;
  monitoring_since?: string | null;
}

// ── Session Stats + Dispatch Log ──────────────────────────────────────────────

export interface DispatchLogEntry {
  id: string;
  timestamp: string;
  emergency_type: string;
  priority: string;
  hospital_name: string;
  hospital_id: string;
  eta_minutes: number;
  improvement_pct: number;
  distance_km: number;
  status: string;
}

export interface SessionStats {
  total_incidents: number;
  total_time_saved_minutes: number;
  total_autonomous_reroutes: number;
  avg_improvement_pct: number;
  session_start: string;
  dispatch_log: DispatchLogEntry[];
}
