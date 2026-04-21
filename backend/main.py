"""
ER Route Optimizer – FastAPI Backend
======================================
AI-powered emergency vehicle routing using:
  • GradientBoostingRegressor (traffic prediction)
  • A* search with geodesic heuristic (routing)
  • Composite hospital scoring engine

Startup: loads ML model + road graph into memory for sub-100ms inference.
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import incident, simulate, hospitals, model, demo, nlp, agent
from services.ml_predictor import predictor
from services.graph_builder import build_nyc_graph
from services.hospital_scorer import scorer
from state import app_state

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("er_route_optimizer")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load heavy resources at startup, clean up on shutdown."""
    t0 = time.time()
    logger.info("🚑 ER Route Optimizer starting up …")

    # 1. Load / train ML model
    logger.info("Loading traffic prediction model …")
    predictor.load_model()
    app_state.ml_predictor = predictor

    # 2. Build road graph
    logger.info("Building NYC road network graph …")
    app_state.graph = build_nyc_graph()
    node_count = app_state.graph.number_of_nodes()
    edge_count = app_state.graph.number_of_edges()
    logger.info(f"Graph ready: {node_count} nodes, {edge_count} edges")

    # 3. Hospital scorer
    app_state.hospital_scorer = scorer

    elapsed = time.time() - t0
    logger.info(f"✅ Startup complete in {elapsed:.2f}s — system ready")

    yield

    logger.info("Shutting down ER Route Optimizer …")


# ── FastAPI application ───────────────────────────────────────────────────────
app = FastAPI(
    title="ER Route Optimizer API",
    description=(
        "AI-powered emergency vehicle routing. "
        "Combines traffic prediction (GBR), A* pathfinding, and hospital scoring."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS – open for hackathon demo
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(incident.router, prefix="/api/incident",  tags=["Routing"])
app.include_router(simulate.router, prefix="/api/simulate",  tags=["Simulation"])
app.include_router(hospitals.router, prefix="/api/hospitals", tags=["Hospitals"])
app.include_router(model.router,    prefix="/api/model",     tags=["ML Model"])
app.include_router(demo.router,     prefix="/api/demo",      tags=["Demo"])
app.include_router(nlp.router,      prefix="/api/nlp",       tags=["NLP Parser"])
app.include_router(agent.router,    prefix="/api/agent",     tags=["Autonomous Agent"])


@app.get("/health", tags=["System"])
async def health_check():
    """System health and readiness check."""
    graph_ready = app_state.graph is not None
    model_ready = app_state.ml_predictor is not None and app_state.ml_predictor._loaded
    return {
        "status": "healthy" if (graph_ready and model_ready) else "degraded",
        "graph_nodes": app_state.graph.number_of_nodes() if graph_ready else 0,
        "graph_edges": app_state.graph.number_of_edges() if graph_ready else 0,
        "model_loaded": model_ready,
        "hospitals_loaded": len(app_state.hospital_scorer.get_all_hospitals()) if app_state.hospital_scorer else 0,
    }


@app.get("/", tags=["System"])
async def root():
    return {
        "name": "ER Route Optimizer API",
        "tagline": "AI-powered emergency vehicle routing",
        "version": "1.0.0",
        "docs": "/docs",
    }
