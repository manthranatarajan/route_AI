"""
Demo Scenarios Router
GET /api/demo/scenarios        – list all demo scenarios
GET /api/demo/scenarios/{id}   – run a specific scenario and return full result
"""
from fastapi import APIRouter, HTTPException
from models.schemas import DemoScenario, IncidentRequest, ResponseMode, EmergencyType, PriorityLevel
from routers.incident import route_incident

router = APIRouter()

DEMO_SCENARIOS = [
    {
        "id": "times_square_cardiac",
        "name": "Times Square Cardiac Arrest",
        "description": "Patient in cardiac arrest at Times Square. Rush hour traffic (5pm weekday). System must find cardiac-capable hospital avoiding Midtown gridlock.",
        "incident_lat": 40.7580,
        "incident_lon": -73.9855,
        "incident_type": "ambulance",
        "emergency_type": "Cardiac Arrest",
        "priority": "CRITICAL",
        "timestamp_hour": 17,
        "timestamp_day": 2,
        "expected_congestion": "HIGH",
        "narrative": "Rush hour conditions. 7th Ave and Broadway highly congested. A* routes via FDR Drive to NYU Langone — 34% faster than static shortest-path.",
    },
    {
        "id": "brooklyn_bridge_trauma",
        "name": "Brooklyn Bridge Trauma",
        "description": "Multi-vehicle accident on the Brooklyn Bridge. Cross-borough routing needed to nearest trauma center.",
        "incident_lat": 40.7061,
        "incident_lon": -73.9969,
        "incident_type": "ambulance",
        "emergency_type": "Trauma",
        "priority": "CRITICAL",
        "timestamp_hour": 14,
        "timestamp_day": 1,
        "expected_congestion": "MODERATE",
        "narrative": "Bridge partially blocked. Bellevue Hospital reachable via Park Row and FDR. Kings County accessible via alternate bridge.",
    },
    {
        "id": "midtown_rush_stroke",
        "name": "Midtown Rush Hour Stroke",
        "description": "Stroke victim at 34th & 5th Ave during peak morning rush. Every minute counts for stroke treatment.",
        "incident_lat": 40.7484,
        "incident_lon": -73.9967,
        "incident_type": "ambulance",
        "emergency_type": "Stroke",
        "priority": "CRITICAL",
        "timestamp_hour": 8,
        "timestamp_day": 3,
        "expected_congestion": "CRITICAL",
        "narrative": "8am weekday. Extreme congestion on all Midtown arteries. A* finds route via 2nd Ave to Weill Cornell Stroke Center — avoids 5th Ave gridlock.",
    },
    {
        "id": "hospital_at_capacity",
        "name": "Primary Hospital at Capacity",
        "description": "Nearest hospital (Bellevue) at 98% capacity. System must intelligently route to next-best option.",
        "incident_lat": 40.7480,
        "incident_lon": -73.9850,
        "incident_type": "ambulance",
        "emergency_type": "Cardiac Arrest",
        "priority": "CRITICAL",
        "timestamp_hour": 21,
        "timestamp_day": 5,
        "expected_congestion": "LOW",
        "narrative": "Weekend evening. Bellevue overloaded. System scores NYU Langone as optimal combining ETA (7 min) + availability (76% load). Demonstrates hospital scoring engine.",
    },
    {
        "id": "upper_east_trauma",
        "name": "Upper East Side Trauma",
        "description": "Pedestrian struck near 72nd & Park Ave. Multiple capable hospitals nearby — system picks optimal based on load + ETA.",
        "incident_lat": 40.7700,
        "incident_lon": -73.9590,
        "incident_type": "ambulance",
        "emergency_type": "Trauma",
        "priority": "HIGH",
        "timestamp_hour": 12,
        "timestamp_day": 0,
        "expected_congestion": "MODERATE",
        "narrative": "Monday noon. Weill Cornell (4 min) vs Mount Sinai (8 min) vs Lenox Hill (3 min but 87% load). System picks Weill Cornell for best composite score.",
    },
]


@router.get("/scenarios")
async def list_scenarios():
    """Return all available demo scenarios."""
    return {"scenarios": DEMO_SCENARIOS, "count": len(DEMO_SCENARIOS)}


@router.get("/scenarios/{scenario_id}")
async def run_scenario(scenario_id: str):
    """
    Run a pre-built demo scenario and return full routing result.
    Perfect for live demo — pre-baked, impressive, and fast.
    """
    scenario = next((s for s in DEMO_SCENARIOS if s["id"] == scenario_id), None)
    if not scenario:
        raise HTTPException(status_code=404, detail=f"Scenario '{scenario_id}' not found")

    # Map scenario data to IncidentRequest
    # Handle emergency type mapping
    etype_map = {
        "Cardiac Arrest": EmergencyType.cardiac,
        "Trauma": EmergencyType.trauma,
        "Stroke": EmergencyType.stroke,
        "Fire": EmergencyType.fire,
        "Multi-vehicle Accident": EmergencyType.accident,
    }
    priority_map = {
        "CRITICAL": PriorityLevel.critical,
        "HIGH": PriorityLevel.high,
        "MEDIUM": PriorityLevel.medium,
    }

    request = IncidentRequest(
        lat=scenario["incident_lat"],
        lon=scenario["incident_lon"],
        type=ResponseMode.ambulance,
        emergency_type=etype_map.get(scenario["emergency_type"], EmergencyType.other),
        priority=priority_map.get(scenario["priority"], PriorityLevel.critical),
        timestamp_hour=scenario["timestamp_hour"],
        timestamp_day=scenario["timestamp_day"],
    )

    result = await route_incident(request)
    return {
        "scenario": scenario,
        "result": result,
    }
