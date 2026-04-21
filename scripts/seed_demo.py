"""
Seed Demo Scenarios
====================
Usage:
    python scripts/seed_demo.py

Pre-warms the backend by running all 5 demo scenarios.
Ensures the ML model is loaded and cached for fast demo performance.
Run this before a live demo to avoid cold-start latency.
"""
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx

API_URL = "http://localhost:8000"
SCENARIOS_PATH = Path(__file__).parent.parent / "data" / "sample" / "demo_scenarios.json"


async def seed():
    print("=" * 60)
    print("ER Route Optimizer – Demo Seeder")
    print("=" * 60)

    # Health check
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{API_URL}/health", timeout=10)
            health = r.json()
            print(f"Backend health: {health['status']}")
            print(f"  Graph: {health['graph_nodes']} nodes, {health['graph_edges']} edges")
            print(f"  Model loaded: {health['model_loaded']}")
            print(f"  Hospitals: {health['hospitals_loaded']}\n")
    except Exception as e:
        print(f"Could not reach backend at {API_URL}: {e}")
        print("Make sure the backend is running: cd backend && uvicorn main:app --reload")
        return

    # Load scenarios
    with open(SCENARIOS_PATH) as f:
        scenarios = json.load(f)

    print(f"Pre-warming {len(scenarios)} demo scenarios …\n")

    async with httpx.AsyncClient(timeout=30) as client:
        for sc in scenarios:
            t0 = time.time()
            try:
                r = await client.get(f"{API_URL}/api/demo/scenarios/{sc['id']}")
                elapsed = (time.time() - t0) * 1000
                data = r.json()
                metrics = data.get("result", {}).get("metrics", {})
                print(f"  ✅ {sc['name']}")
                print(f"     ETA: {metrics.get('ai_astar_eta', '--')} min (A*) vs {metrics.get('static_dijkstra_eta', '--')} min (Dijkstra)")
                print(f"     Improvement: {metrics.get('improvement_pct', 0):.1f}%  |  Latency: {elapsed:.0f} ms")
            except Exception as e:
                print(f"  ❌ {sc['name']}: {e}")

    print("\n✅ Demo seeding complete — system ready for presentation!")


if __name__ == "__main__":
    asyncio.run(seed())
