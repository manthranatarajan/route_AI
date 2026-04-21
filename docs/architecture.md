# ER Route Optimizer — Architecture Documentation

## Overview

ER Route Optimizer is a full-stack AI decision-support system for emergency vehicle dispatch. It combines three intelligent subsystems — traffic prediction, graph-based routing, and hospital scoring — into a real-time routing pipeline exposed through a FastAPI backend and Next.js dashboard.

The system is designed so every component can be upgraded independently: swap the synthetic graph for full OSMnx data, replace the demo ML model with one trained on a larger real dataset, or hook in a live traffic feed — the architecture remains unchanged.

---

## Component Breakdown

### 1. Frontend Dashboard (`/frontend`)

**Technology**: Next.js 14, TypeScript, Tailwind CSS, react-leaflet, recharts

**Responsibilities**:
- Render the interactive Leaflet map with CartoDB DarkMatter tiles (dark ops aesthetic)
- Accept incident placement via map click
- Dispatch routing requests to the backend API
- Render three route overlays: Dijkstra baseline (blue dashed), A\* optimized (green solid), rerouted (orange solid)
- Display alert banners for traffic spike events with slide-in animation
- Show real-time metrics: ETA comparison, congestion score, decision latency
- Display ML model metrics and feature importance chart
- Hospital ranking panel with load bars and mini bar chart

**Key design decision**: All Leaflet code uses `dynamic()` import with `ssr: false` to avoid server-side rendering issues with the browser-only Leaflet library.

**State management**: Plain React `useState` / `useCallback` — no Redux needed at hackathon scope. State is co-located in `page.tsx` and passed down as props.

---

### 2. Backend API (`/backend`)

**Technology**: FastAPI, Python 3.11, Uvicorn

**Router structure**:
```
POST /api/incident/route      → incident.py
POST /api/simulate/traffic-spike → simulate.py
GET  /api/hospitals/rank      → hospitals.py
GET  /api/model/metrics       → model.py
GET  /api/demo/scenarios/{id} → demo.py
GET  /health                  → main.py
```

**Startup sequence** (lifespan context manager):
1. `MLPredictor.load_model()` — loads joblib artifact or trains in-process
2. `build_nyc_graph()` — constructs NetworkX DiGraph
3. `HospitalScorer()` — loads hospital data from JSON

All three resources are stored in `AppState` (module-level singleton) and shared across all requests. This ensures < 100ms response times — no model loading on each request.

**CORS**: Wildcard allowed for hackathon demo. Production would restrict to specific origins.

---

### 3. ML Prediction Engine (`/backend/services/ml_predictor.py`)

**Model**: `GradientBoostingRegressor` (scikit-learn)

**Training**: `ml/train.py` generates (or loads) the dataset, trains on 80% split, evaluates on 20%.

**Inference**: `MLPredictor.predict_congestion(segment_id, hour, day_of_week, historical_speed, borough)`
Returns `{ predicted_speed_mph, congestion_score, congestion_label }`.

**Feature engineering**:
- Cyclical encoding for hour/day prevents the discontinuity problem (hour 23 → hour 0 should be "close")
- `hour_sin = sin(2π × hour / 24)`, `hour_cos = cos(2π × hour / 24)`
- Borough encoding: Manhattan=0 (slowest), Staten Island=4 (fastest)

**Fallback**: If no saved model exists at startup, `_train_demo_model()` trains a real GBR on synthetic data and saves the artifact. The backend always starts, even on first run.

**Congestion score formula**: `congestion_score = 1.0 - (predicted_speed / 50.0)` clamped to [0, 1].

---

### 4. Routing Engine (`/backend/services/astar_router.py`)

**Algorithm**: A\* (explicit implementation, not library wrapper)

**Heuristic**: `h(n) = haversine_distance(n, goal) / MAX_SPEED_MS`
- Haversine gives geodesic distance in meters
- Dividing by maximum possible speed gives a lower bound on travel time
- This is admissible (never overestimates) → A\* is guaranteed optimal

**Edge weight**: `effective_travel_time_s = travel_time_s × congestion_multiplier`
- `travel_time_s = road_length_m / (base_speed_mph × 0.44704)`
- `congestion_multiplier` starts at 1.0, updated by simulation to 1.2×–3.5×

**Dijkstra baseline**: Same algorithm with `h=0` and `weight=travel_time_s` (base, no congestion). This represents what a naive routing system would produce.

**Improvement metric**: `((dijkstra_eta - astar_eta) / dijkstra_eta) × 100%`

**Graph**: `build_nyc_graph()` in `graph_builder.py` creates a ~120-node, ~200-edge NetworkX DiGraph. Nodes are real Manhattan intersection coordinates. Edges encode road segments with `road_name`, `length_m`, `base_speed_mph`.

---

### 5. Hospital Scoring Engine (`/backend/services/hospital_scorer.py`)

**Score formula** (lower = better hospital choice):
```
final_score = w_load × load_score
            + w_eta  × (eta_minutes / MAX_ETA)
            + w_cong × route_congestion_score
```

**Default weights**: `w_load=0.30, w_eta=0.50, w_cong=0.20`
- ETA dominates because getting there fast is most important
- Load matters — sending to an overwhelmed ER can cause harm
- Congestion captures route quality on the specific path to that hospital

**Weights are configurable** via the `/api/hospitals/rank` endpoint query parameters.

**Availability score** (separate from final_score):
```
availability = (1 - load) × 0.5 + (icu_available/icu_beds) × 0.3 + (beds_available/total_beds) × 0.2
```

---

### 6. Simulation Layer (`/backend/routers/simulate.py`, `/backend/services/graph_builder.py`)

**Traffic spike mechanism**:
1. Accept `TrafficSpikeRequest(lat, lon, radius_km, severity 1-10)`
2. `get_nodes_within_radius()` finds all graph nodes near the spike
3. `update_edge_weights()` applies `congestion_multiplier` to all edges touching those nodes
4. Multiplier range: `1.2×` (minor) → `3.5×` (near-closure)
5. A\* recomputes route with new edge weights
6. Returns before/after ETA comparison

**Reset**: `POST /api/simulate/reset` calls `reset_edge_weights()` → all multipliers back to 1.0.

The graph mutation is **in-place on the shared `AppState.graph`**, so subsequent routing requests immediately see the new congestion state. This is intentional for demo — simulates a persistent disruption.

---

## Data Flow

```
User clicks map
    │
    ▼
Frontend: IncidentRequest { lat, lon, type, emergency_type, hour, day }
    │ POST /api/incident/route
    ▼
Backend: incident.py router
    │
    ├── hospital_scorer.rank_hospitals()
    │     ├── haversine_distance() for each hospital
    │     ├── ml_predictor.predict_congestion() per hospital
    │     └── Sort by final_score
    │
    ├── astar_router.compute_route()
    │     ├── get_nearest_node() for incident + best hospital
    │     ├── astar_search() → optimized path + cost
    │     └── dijkstra_search() → baseline path + cost
    │
    └── Build RouteResponse with RouteSegments + RouteMetrics
            │
            ▼
Frontend receives response
    ├── Renders optimized route (green) on map
    ├── Renders baseline route (blue dashed) on map
    ├── Updates hospital ranking panel
    └── Updates metrics panel (ETA comparison, improvement %)
```

---

## ML Inference Flow

```
Request received: { segment_id=72, hour=17, day=2, historical_speed=35.0 }
    │
    ▼
_build_features():
    hour_sin = sin(2π × 17/24) = 0.991
    hour_cos = cos(2π × 17/24) = -0.131
    day_sin  = sin(2π × 2/7)   = 0.782
    day_cos  = cos(2π × 2/7)   = 0.623
    is_rush_hour = 1 (17:00 weekday)
    is_weekend = 0
    ...
    │
    ▼
GradientBoostingRegressor.predict([features])
    │
    ▼
predicted_speed_mph = 14.2
congestion_score = 1.0 - 14.2/50.0 = 0.716
congestion_label = "HIGH"
```

---

## Routing Flow

```
Incident: [40.7580, -73.9855] (Times Square)
Best Hospital: NYU Langone [40.7425, -73.9741]
    │
    ▼
get_nearest_node(40.7580, -73.9855) → node 31 ("42nd & Times Sq")
get_nearest_node(40.7425, -73.9741) → node 70 ("34th & 1st Ave")
    │
    ▼
A* search: 31 → 70
    Open: [(h(31,70)=0, 31)]
    Expand 31: neighbors {28, 32, 34, 35, 75}
    Push (g+h for each)...
    ...converges to path: 31→32→38→29→33→72→71→70
    Total cost: 748 seconds = 12.5 minutes
    │
    ▼
Dijkstra: 31 → 70
    path: 31→28→25→24→27→70 (shorter distance but ignores rush-hour FDR advantage)
    Total cost: 1092 seconds = 18.2 minutes
    │
    ▼
Improvement: (18.2 - 12.5) / 18.2 × 100 = 31.3%
```

---

## Reroute Event Flow

```
User clicks "Inject Traffic Spike"
    │
    ▼
Frontend: finds midpoint of current route → spike location
    │ POST /api/simulate/traffic-spike { lat, lon, radius=0.5km, severity=8 }
    ▼
Backend: simulate.py
    │
    ├── Pre-spike A* ETA = 12.5 min (stored from last route)
    │
    ├── update_edge_weights(G, spike_lat, spike_lon, 0.5, 2.7×)
    │     Affected: nodes within 500m → 8 edges updated
    │
    ├── Post-spike A* search → new path (avoids congested edges)
    │     New ETA: 10.8 min (found alternate path via 1st Ave)
    │
    └── SimulateResponse {
            affected_edges: 8,
            congestion_multiplier: 2.7,
            original_eta: 12.5,
            new_eta: 10.8,
            time_saved: 1.7 min,
            new_route: [coordinates...],
            alert_message: "..."
        }
    │
    ▼
Frontend:
    ├── Shows orange rerouted polyline on map
    ├── Shows red traffic spike circle
    ├── Shows alert banner "REROUTE COMPLETE — Saved 1.7 min"
    └── Updates metrics panel with rerouted ETA
```
