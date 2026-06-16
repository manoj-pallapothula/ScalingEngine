"""
Traffic metrics models.
TrafficMetric — a single measurement of one signal.
ServiceMetrics — all signals for one service at one point in time.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class MetricType(str, Enum):
    RPS = "rps"                          # requests per second
    ERROR_RATE = "error_rate"            # percentage of failed requests
    LATENCY_P99 = "latency_p99"          # 99th percentile latency in ms
    LATENCY_P95 = "latency_p95"          # 95th percentile latency in ms
    LATENCY_P50 = "latency_p50"          # 50th percentile latency in ms
    ACTIVE_CONNECTIONS = "active_connections"  # concurrent connections
    CPU_USAGE = "cpu_usage"              # CPU usage percent
    MEMORY_USAGE = "memory_usage"        # memory usage percent


@dataclass
class TrafficMetric:
    """A single traffic metric measurement."""
    service: str
    metric_type: MetricType
    value: float
    timestamp: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    labels: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "service": self.service,
            "metric_type": self.metric_type.value,
            "value": self.value,
            "timestamp": self.timestamp,
            "labels": self.labels,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TrafficMetric":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            service=data["service"],
            metric_type=MetricType(data["metric_type"]),
            value=data["value"],
            timestamp=data.get("timestamp", time.time()),
            labels=data.get("labels", {}),
        )


@dataclass
class ServiceMetrics:
    """
    All traffic signals for one service at one point in time.
    This is what the scaling engine reads to make decisions.
    """
    service: str
    timestamp: float = field(default_factory=time.time)
    rps: float = 0.0                    # requests per second
    error_rate: float = 0.0             # 0.0 to 1.0
    latency_p99: float = 0.0            # milliseconds
    latency_p95: float = 0.0            # milliseconds
    latency_p50: float = 0.0            # milliseconds
    active_connections: int = 0
    cpu_usage: float = 0.0              # 0.0 to 100.0
    memory_usage: float = 0.0           # 0.0 to 100.0
    current_replicas: int = 1
    window_seconds: int = 60            # averaging window

    def is_healthy(
        self,
        max_error_rate: float = 0.05,
        max_latency_p99: float = 500.0,
        max_cpu: float = 80.0,
    ) -> bool:
        """Returns True if all signals are within healthy bounds."""
        return (
            self.error_rate <= max_error_rate and
            self.latency_p99 <= max_latency_p99 and
            self.cpu_usage <= max_cpu
        )

    def rps_per_replica(self) -> float:
        """RPS normalized per replica — used for scaling target calculation."""
        if self.current_replicas == 0:
            return 0.0
        return self.rps / self.current_replicas

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "timestamp": self.timestamp,
            "rps": round(self.rps, 2),
            "error_rate": round(self.error_rate, 4),
            "latency_p99": round(self.latency_p99, 2),
            "latency_p95": round(self.latency_p95, 2),
            "latency_p50": round(self.latency_p50, 2),
            "active_connections": self.active_connections,
            "cpu_usage": round(self.cpu_usage, 2),
            "memory_usage": round(self.memory_usage, 2),
            "current_replicas": self.current_replicas,
            "rps_per_replica": round(self.rps_per_replica(), 2),
            "is_healthy": self.is_healthy(),
            "window_seconds": self.window_seconds,
        }


@dataclass
class RollingWindow:
    """
    Rolling average of a metric over a time window.
    Used for smoothing — prevents scaling on momentary spikes.
    """
    service: str
    metric_type: MetricType
    window_seconds: int
    values: list[tuple[float, float]] = field(default_factory=list)  # (timestamp, value)

    def add(self, value: float, timestamp: float | None = None) -> None:
        ts = timestamp or time.time()
        self.values.append((ts, value))
        self._evict()

    def _evict(self) -> None:
        """Remove values outside the window."""
        cutoff = time.time() - self.window_seconds
        self.values = [(ts, v) for ts, v in self.values if ts >= cutoff]

    def average(self) -> float | None:
        self._evict()
        if not self.values:
            return None
        return sum(v for _, v in self.values) / len(self.values)

    def latest(self) -> float | None:
        if not self.values:
            return None
        return self.values[-1][1]

    def count(self) -> int:
        self._evict()
        return len(self.values)