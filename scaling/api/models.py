"""
Pydantic models for API request/response schemas.
"""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel


# ── Metrics ──────────────────────────────────────────────────────────────────
class MetricsIngestRequest(BaseModel):
    service: str
    rps: float = 0.0
    error_rate: float = 0.0
    latency_p99: float = 0.0
    latency_p95: float = 0.0
    latency_p50: float = 0.0
    active_connections: int = 0
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    current_replicas: int = 1
    timestamp: float | None = None


class MetricsResponse(BaseModel):
    service: str
    rps: float
    error_rate: float
    latency_p99: float
    latency_p95: float
    latency_p50: float
    cpu_usage: float
    memory_usage: float
    current_replicas: int
    rps_per_replica: float
    is_healthy: bool


# ── Scaling ───────────────────────────────────────────────────────────────────
class ScalingPolicyRequest(BaseModel):
    service: str
    min_replicas: int = 1
    max_replicas: int = 10
    target_rps_per_replica: float = 100.0
    target_latency_p99_ms: float = 300.0
    max_error_rate: float = 0.05
    max_cpu_percent: float = 75.0
    scale_up_threshold: float = 0.8
    scale_down_threshold: float = 0.4
    cooldown_seconds: int = 120
    scale_up_step: int = 1
    scale_down_step: int = 1


class EvaluateRequest(BaseModel):
    service: str
    rps: float
    error_rate: float = 0.0
    latency_p99: float = 0.0
    latency_p95: float = 0.0
    latency_p50: float = 0.0
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    current_replicas: int = 1


class ScalingDecisionResponse(BaseModel):
    id: str
    service: str
    action: str
    current_replicas: int
    target_replicas: int
    replica_delta: int
    reason: str
    confidence: float
    timestamp: float
    message: str


# ── Simulation ────────────────────────────────────────────────────────────────
class SimulationRequest(BaseModel):
    service: str
    pattern: str = "gradual_ramp"
    base_rps: float = 50.0
    peak_rps: float = 300.0
    duration_seconds: int = 1800
    step_seconds: int = 60
    min_replicas: int = 1
    max_replicas: int = 10
    target_rps_per_replica: float = 100.0
    cooldown_seconds: int = 30


class ForecastRequest(BaseModel):
    service: str
    target_rps_per_replica: float = 100.0
    current_replicas: int = 1


# ── Health ────────────────────────────────────────────────────────────────────
class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"
    environment: str = "development"