# Architecture Diagram

## System Architecture (Mermaid)

```mermaid
graph TB
    subgraph DataSources["Data Sources"]
        DS1["NYC DOT Traffic Speeds<br/>data.cityofnewyork.us"]
        DS2["OpenStreetMap NYC<br/>geofabrik.de"]
        DS3["HHS Hospital Utilization<br/>public-data-hub-dhhs.hub.arcgis.com"]
    end

    subgraph Preprocessing["Preprocessing Pipeline (ml/preprocess.py)"]
        PP1["Load / Generate Traffic CSV"]
        PP2["Feature Engineering<br/>cyclical encoding, rush hour flags"]
        PP3["Train/Val Split 80/20"]
    end

    subgraph MLTraining["ML Training (ml/train.py)"]
        ML1["GradientBoostingRegressor<br/>n_estimators=200, depth=4"]
        ML2["Evaluate: MAE, RMSE, R²"]
        ML3["Save traffic_predictor.joblib"]
        ML4["Save metrics.json"]
    end

    subgraph GraphBuild["Graph Building (services/graph_builder.py)"]
        GB1["120-node Manhattan Grid<br/>real lat/lon coordinates"]
        GB2["200 directed edges<br/>road_name, length, speed"]
        GB3["NetworkX DiGraph"]
    end

    subgraph Backend["FastAPI Backend (Port 8000)"]
        direction TB
        BK_M["main.py — startup loads model + graph"]
        
        subgraph Routers["API Routers"]
            R1["POST /api/incident/route"]
            R2["POST /api/simulate/traffic-spike"]
            R3["GET /api/hospitals/rank"]
            R4["GET /api/model/metrics"]
            R5["GET /api/demo/scenarios/{id}"]
        end

        subgraph Services["Core Services"]
            SV1["MLPredictor<br/>predict_congestion()"]
            SV2["AstarRouter<br/>astar_search()<br/>dijkstra_search()"]
            SV3["HospitalScorer<br/>rank_hospitals()<br/>composite score"]
        end
    end

    subgraph Frontend["Next.js Frontend (Port 3000)"]
        FE1["page.tsx — App State"]
        FE2["MapComponent<br/>react-leaflet<br/>3 route overlays"]
        FE3["IncidentPanel<br/>mode, type, priority"]
        FE4["HospitalRanking<br/>ranked cards + chart"]
        FE5["MetricsPanel<br/>A* vs Dijkstra ETA"]
        FE6["ModelMetricsPanel<br/>MAE, R², feature importance"]
        FE7["AlertBanner<br/>reroute notifications"]
    end

    %% Data flow
    DS1 --> PP1
    DS2 --> GB1
    DS3 --> SV3

    PP1 --> PP2 --> PP3 --> ML1
    ML1 --> ML2 --> ML3 --> ML4

    GB1 --> GB2 --> GB3

    ML3 --> SV1
    GB3 --> SV2

    BK_M --> SV1
    BK_M --> SV2
    BK_M --> SV3

    R1 --> SV1
    R1 --> SV2
    R1 --> SV3

    R2 --> SV2
    R3 --> SV3
    R4 --> SV1
    R5 --> R1

    Frontend --> |"REST API calls"| Backend
    FE1 --> FE2
    FE1 --> FE3
    FE1 --> FE4
    FE1 --> FE5
    FE1 --> FE6
    FE1 --> FE7
```

---

## Real-Time Routing Sequence

```mermaid
sequenceDiagram
    actor User
    participant Map as Leaflet Map
    participant UI as React State
    participant API as FastAPI
    participant ML as MLPredictor
    participant Router as A* Router
    participant Scorer as HospitalScorer

    User->>Map: Click to place incident [lat, lon]
    Map->>UI: onMapClick(lat, lon)
    UI->>UI: Update incident state
    User->>UI: Click "Dispatch"
    
    UI->>API: POST /api/incident/route
    API->>ML: predict_congestion(segment_id, hour, day)
    ML-->>API: { speed: 14.2 mph, congestion: 0.72 }
    
    API->>Scorer: rank_hospitals(incident_lat, incident_lon)
    Scorer->>ML: predict_congestion (per hospital route)
    ML-->>Scorer: congestion scores
    Scorer-->>API: ranked hospitals [NYU Langone #1, ...]
    
    API->>Router: astar_search(incident_node → hospital_node)
    Router-->>API: path=[31,32,38,29,33,72,71,70], cost=748s
    
    API->>Router: dijkstra_search(incident_node → hospital_node)
    Router-->>API: path=[31,28,25,24,27,70], cost=1092s
    
    API-->>UI: RouteResponse { optimized_route, original_route, metrics }
    UI->>Map: Render green A* route + blue Dijkstra route
    UI->>UI: Update hospital ranking panel
    UI->>UI: Update metrics panel (12.5 min vs 18.2 min, 31.3% faster)
```

---

## Traffic Spike & Reroute Flow

```mermaid
sequenceDiagram
    actor User
    participant UI as React State
    participant API as FastAPI
    participant Graph as NetworkX Graph
    participant Router as A* Router

    Note over UI: Route already displayed
    User->>UI: Click "Inject Traffic Spike"
    UI->>UI: Find route midpoint → spike location
    UI->>UI: Show alert: "Traffic Spike Detected — Rerouting…"
    UI->>UI: Render red spike circle on map
    
    UI->>API: POST /api/simulate/traffic-spike<br/>{ lat, lon, radius=0.5km, severity=8 }
    
    API->>Graph: get_nodes_within_radius(lat, lon, 0.5km)
    Graph-->>API: [nodes 33, 72, 73, 74]
    
    API->>Graph: update_edge_weights(nodes, multiplier=2.7×)
    Graph-->>API: 8 edges updated
    
    API->>Router: astar_search (with updated weights)
    Note over Router: Avoids congested edges<br/>Finds alternate path via 1st Ave
    Router-->>API: new path, cost=648s = 10.8 min
    
    API-->>UI: SimulateResponse {<br/>  original_eta: 12.5,<br/>  new_eta: 10.8,<br/>  time_saved: 1.7 min,<br/>  new_route: [coords...]<br/>}
    
    UI->>UI: Render orange rerouted polyline
    UI->>UI: Update metrics (rerouted_eta=10.8)
    UI->>UI: Show success alert: "REROUTE COMPLETE — Saved 1.7 min"
```

---

## Hospital Scoring Logic

```mermaid
graph LR
    I["Incident Location"]
    
    subgraph For Each Hospital
        D["haversine_distance()<br/>→ dist_km"]
        E["eta = dist / avg_speed<br/>→ eta_minutes"]
        L["load_score<br/>(occupancy ratio)"]
        C["ml.predict_congestion()<br/>→ cong_score"]
        A["availability_score<br/>= 0.5×(1-load) + 0.3×ICU + 0.2×beds"]
        F["final_score<br/>= 0.3×load + 0.5×norm_eta + 0.2×cong"]
    end
    
    R["Ranked List<br/>(sorted by final_score ↑)"]
    
    I --> D --> E
    E --> F
    L --> F
    L --> A
    C --> F
    F --> R
```
