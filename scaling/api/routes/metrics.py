"""
Metrics API routes.
POST /api/v1/metrics/ingest  — ingest traffic metrics
GET  /api/v1/metrics/{service} — get current metrics
"""
from __future__ import annotations

import time
from fastapi import APIRouter, HTTPException

from scaling.api.models import MetricsIngestRequest, MetricsResponse
from scaling.metrics.models import ServiceMetrics
from scaling.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

# In-memory metrics store — replaced by PostgreSQL in production
_metrics_store: dict[str, ServiceMetrics] = {}


@router.post("/metrics/ingest", response_model=MetricsResponse)
def ingest_metrics(request: MetricsIngestRequest):
    """Ingest current traffic metrics for a service."""
    metrics = ServiceMetrics(
        service=request.service,
        rps=request.rps,
        error_rate=request.error_rate,
        latency_p99=request.latency_p99,
        latency_p95=request.latency_p95,
        latency_p50=request.latency_p50,
        active_connections=request.active_connections,
        cpu_usage=request.cpu_usage,
        memory_usage=request.memory_usage,
        current_replicas=request.current_replicas,
        timestamp=request.timestamp or time.time(),
    )
    _metrics_store[request.service] = metrics
    logger.info(f"[api] Ingested metrics for {request.service}: RPS={request.rps}")
    return MetricsResponse(
        service=metrics.service,
        rps=metrics.rps,
        error_rate=metrics.error_rate,
        latency_p99=metrics.latency_p99,
        latency_p95=metrics.latency_p95,
        latency_p50=metrics.latency_p50,
        cpu_usage=metrics.cpu_usage,
        memory_usage=metrics.memory_usage,
        current_replicas=metrics.current_replicas,
        rps_per_replica=metrics.rps_per_replica(),
        is_healthy=metrics.is_healthy(),
    )


@router.get("/metrics/{service}", response_model=MetricsResponse)
def get_metrics(service: str):
    """Get current metrics for a service."""
    metrics = _metrics_store.get(service)
    if not metrics:
        raise HTTPException(status_code=404, detail=f"No metrics for {service}")
    return MetricsResponse(
        service=metrics.service,
        rps=metrics.rps,
        error_rate=metrics.error_rate,
        latency_p99=metrics.latency_p99,
        latency_p95=metrics.latency_p95,
        latency_p50=metrics.latency_p50,
        cpu_usage=metrics.cpu_usage,
        memory_usage=metrics.memory_usage,
        current_replicas=metrics.current_replicas,
        rps_per_replica=metrics.rps_per_replica(),
        is_healthy=metrics.is_healthy(),
    )


@router.get("/metrics")
def list_services():
    """List all services with metrics."""
    return {
        "services": list(_metrics_store.keys()),
        "count": len(_metrics_store),
    }