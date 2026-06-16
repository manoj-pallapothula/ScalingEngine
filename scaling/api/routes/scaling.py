"""
Scaling API routes.
POST /api/v1/scaling/policy    — register scaling policy
POST /api/v1/scaling/evaluate  — evaluate metrics and get decision
GET  /api/v1/scaling/decisions — list recent decisions
GET  /api/v1/scaling/status    — get status for a service
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from scaling.api.models import (
    ScalingPolicyRequest, EvaluateRequest, ScalingDecisionResponse
)
from scaling.engine.models import ScalingPolicy
from scaling.engine.orchestrator import ScalingOrchestrator
from scaling.metrics.models import ServiceMetrics
from scaling.prediction.forecaster import TimeSeriesForecaster
from scaling.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

# Global orchestrator and forecaster
_orchestrator = ScalingOrchestrator()
_forecaster = TimeSeriesForecaster()


@router.post("/scaling/policy")
def create_policy(request: ScalingPolicyRequest):
    """Register or update a scaling policy for a service."""
    policy = ScalingPolicy(
        service=request.service,
        min_replicas=request.min_replicas,
        max_replicas=request.max_replicas,
        target_rps_per_replica=request.target_rps_per_replica,
        target_latency_p99_ms=request.target_latency_p99_ms,
        max_error_rate=request.max_error_rate,
        max_cpu_percent=request.max_cpu_percent,
        scale_up_threshold=request.scale_up_threshold,
        scale_down_threshold=request.scale_down_threshold,
        cooldown_seconds=request.cooldown_seconds,
        scale_up_step=request.scale_up_step,
        scale_down_step=request.scale_down_step,
    )
    _orchestrator.add_policy(policy)
    return {"status": "ok", "policy": policy.to_dict()}


@router.post("/scaling/evaluate", response_model=ScalingDecisionResponse)
def evaluate(request: EvaluateRequest):
    """Evaluate current metrics and return a scaling decision."""
    metrics = ServiceMetrics(
        service=request.service,
        rps=request.rps,
        error_rate=request.error_rate,
        latency_p99=request.latency_p99,
        latency_p95=request.latency_p95,
        latency_p50=request.latency_p50,
        cpu_usage=request.cpu_usage,
        memory_usage=request.memory_usage,
        current_replicas=request.current_replicas,
    )
    _forecaster.add_metrics(metrics)
    decision = _orchestrator.evaluate(metrics)
    return ScalingDecisionResponse(
        id=decision.id,
        service=decision.service,
        action=decision.action.value,
        current_replicas=decision.current_replicas,
        target_replicas=decision.target_replicas,
        replica_delta=decision.replica_delta,
        reason=decision.reason.value,
        confidence=decision.confidence,
        timestamp=decision.timestamp,
        message=decision.message,
    )


@router.get("/scaling/decisions")
def list_decisions(service: str | None = None, limit: int = 20):
    """List recent scaling decisions."""
    decisions = _orchestrator.get_decisions(service=service, limit=limit)
    return {
        "decisions": [d.to_dict() for d in decisions],
        "count": len(decisions),
    }


@router.get("/scaling/events")
def list_events(service: str | None = None, limit: int = 20):
    """List recent scaling events that were executed."""
    events = _orchestrator.get_events(service=service, limit=limit)
    return {
        "events": [e.to_dict() for e in events],
        "count": len(events),
    }


@router.get("/scaling/status/{service}")
def get_status(service: str):
    """Get current scaling status for a service."""
    return _orchestrator.get_status(service)


@router.get("/scaling/forecast/{service}")
def get_forecast(
    service: str,
    target_rps_per_replica: float = 100.0,
    current_replicas: int = 1,
):
    """Get traffic forecast for a service."""
    forecast = _forecaster.forecast(
        service=service,
        target_rps_per_replica=target_rps_per_replica,
        current_replicas=current_replicas,
    )
    if not forecast:
        raise HTTPException(
            status_code=404,
            detail=f"Not enough history to forecast for {service}"
        )
    return forecast.to_dict()


@router.post("/scaling/reset/{service}")
def reset_service(service: str):
    """Reset cooldown and history for a service."""
    _orchestrator.reset_service(service)
    return {"status": "ok", "service": service}