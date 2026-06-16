"""
ScalingEngine FastAPI application.
Wires together metrics, scaling, simulation, and Kubernetes routes.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

from scaling.api.routes import metrics, scaling, simulation, kubernetes
from scaling.api.models import HealthResponse
from scaling.utils.config import settings
from scaling.utils.logger import get_logger

logger = get_logger(__name__)

# ── Prometheus metrics ────────────────────────────────────────────────────────
evaluations_total = Counter(
    "scaling_evaluations_total",
    "Total scaling evaluations",
    ["service", "action"],
)
scale_events_total = Counter(
    "scaling_events_total",
    "Total scaling events executed",
    ["service", "action"],
)
evaluation_duration = Histogram(
    "scaling_evaluation_duration_seconds",
    "Time to evaluate scaling decision",
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5],
)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="ScalingEngine",
    description="Adaptive Traffic-Aware Kubernetes Autoscaler",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ────────────────────────────────────────────────────────────────────
app.include_router(metrics.router, prefix="/api/v1", tags=["metrics"])
app.include_router(scaling.router, prefix="/api/v1", tags=["scaling"])
app.include_router(simulation.router, prefix="/api/v1", tags=["simulation"])
app.include_router(kubernetes.router, prefix="/api/v1", tags=["kubernetes"])


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="ok",
        version="1.0.0",
        environment=settings.app_env,
    )


@app.get("/metrics")
def prom_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/")
def root():
    return {
        "name": "ScalingEngine",
        "version": "1.0.0",
        "description": "Adaptive Traffic-Aware Kubernetes Autoscaler",
        "docs": "/docs",
        "health": "/health",
        "endpoints": [
            "POST /api/v1/metrics/ingest",
            "POST /api/v1/scaling/policy",
            "POST /api/v1/scaling/evaluate",
            "GET  /api/v1/scaling/decisions",
            "GET  /api/v1/scaling/forecast/{service}",
            "POST /api/v1/simulation/run",
            "GET  /api/v1/kubernetes/deployments",
        ],
    }