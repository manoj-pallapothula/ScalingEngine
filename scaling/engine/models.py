"""
Scaling engine models.
ScalingPolicy — rules for a service (min/max replicas, targets).
ScalingDecision — what the engine decided and why.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ScalingAction(str, Enum):
    SCALE_UP = "scale_up"
    SCALE_DOWN = "scale_down"
    HOLD = "hold"


class ScalingReason(str, Enum):
    HIGH_RPS = "high_rps"
    HIGH_ERROR_RATE = "high_error_rate"
    HIGH_LATENCY = "high_latency"
    HIGH_CPU = "high_cpu"
    LOW_RPS = "low_rps"
    LOW_CPU = "low_cpu"
    COOLDOWN_ACTIVE = "cooldown_active"
    AT_MIN_REPLICAS = "at_min_replicas"
    AT_MAX_REPLICAS = "at_max_replicas"
    STABLE = "stable"
    PREDICTED_LOAD = "predicted_load"
    OSCILLATION_DETECTED = "oscillation_detected"


@dataclass
class ScalingPolicy:
    """
    Rules for scaling a service.
    Defines thresholds that trigger scaling decisions.
    """
    service: str
    min_replicas: int = 1
    max_replicas: int = 10
    target_rps_per_replica: float = 100.0
    target_latency_p99_ms: float = 300.0
    max_error_rate: float = 0.05
    max_cpu_percent: float = 75.0
    scale_up_threshold: float = 0.8      # 80% of target triggers scale up
    scale_down_threshold: float = 0.4    # 40% of target triggers scale down
    cooldown_seconds: int = 120
    scale_up_step: int = 1               # replicas to add per scale up
    scale_down_step: int = 1             # replicas to remove per scale down

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "min_replicas": self.min_replicas,
            "max_replicas": self.max_replicas,
            "target_rps_per_replica": self.target_rps_per_replica,
            "target_latency_p99_ms": self.target_latency_p99_ms,
            "max_error_rate": self.max_error_rate,
            "max_cpu_percent": self.max_cpu_percent,
            "scale_up_threshold": self.scale_up_threshold,
            "scale_down_threshold": self.scale_down_threshold,
            "cooldown_seconds": self.cooldown_seconds,
            "scale_up_step": self.scale_up_step,
            "scale_down_step": self.scale_down_step,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScalingPolicy":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class ScalingDecision:
    """
    The output of the scaling engine for one evaluation cycle.
    Contains what action to take, why, and with what confidence.
    """
    service: str
    action: ScalingAction
    current_replicas: int
    target_replicas: int
    reason: ScalingReason
    confidence: float          # 0.0 to 1.0
    timestamp: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    signals: dict[str, Any] = field(default_factory=dict)
    message: str = ""

    @property
    def replica_delta(self) -> int:
        return self.target_replicas - self.current_replicas

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "service": self.service,
            "action": self.action.value,
            "current_replicas": self.current_replicas,
            "target_replicas": self.target_replicas,
            "replica_delta": self.replica_delta,
            "reason": self.reason.value,
            "confidence": round(self.confidence, 3),
            "timestamp": self.timestamp,
            "signals": self.signals,
            "message": self.message,
        }


@dataclass
class ScalingEvent:
    """
    A record of a scaling action that was actually executed.
    Stored in PostgreSQL for audit trail and analysis.
    """
    service: str
    action: ScalingAction
    from_replicas: int
    to_replicas: int
    reason: ScalingReason
    timestamp: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    decision_id: str = ""
    outcome: str = "pending"   # pending, success, failed

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "service": self.service,
            "action": self.action.value,
            "from_replicas": self.from_replicas,
            "to_replicas": self.to_replicas,
            "reason": self.reason.value,
            "timestamp": self.timestamp,
            "decision_id": self.decision_id,
            "outcome": self.outcome,
        }