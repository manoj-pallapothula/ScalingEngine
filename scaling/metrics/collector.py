"""
Traffic metrics collector.
Reads RPS, error rate, latency, and connections from Prometheus.
Falls back to mock data generator when Prometheus is not available.
"""
from __future__ import annotations

import random
import time
import threading
from typing import Any

import requests

from scaling.metrics.models import (
    TrafficMetric, ServiceMetrics, MetricType, RollingWindow
)
from scaling.utils.config import settings
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


class PrometheusCollector:
    """
    Collects traffic metrics from Prometheus.
    Uses instant queries to get current values.
    """

    def __init__(self, prometheus_url: str | None = None):
        self.url = prometheus_url or settings.prometheus_url

    def query(self, promql: str) -> float | None:
        """Run a PromQL instant query and return the scalar result."""
        try:
            resp = requests.get(
                f"{self.url}/api/v1/query",
                params={"query": promql},
                timeout=5,
            )
            data = resp.json()
            if data["status"] == "success" and data["data"]["result"]:
                return float(data["data"]["result"][0]["value"][1])
        except Exception as exc:
            logger.debug(f"[prometheus] Query failed: {exc}")
        return None

    def get_rps(self, service: str) -> float | None:
        return self.query(f'rate(http_requests_total{{service="{service}"}}[1m])')

    def get_error_rate(self, service: str) -> float | None:
        return self.query(
            f'rate(http_requests_total{{service="{service}",status=~"5.."}}[1m]) / '
            f'rate(http_requests_total{{service="{service}"}}[1m])'
        )

    def get_latency_p99(self, service: str) -> float | None:
        return self.query(
            f'histogram_quantile(0.99, rate(http_request_duration_seconds_bucket{{service="{service}"}}[1m])) * 1000'
        )

    def get_latency_p95(self, service: str) -> float | None:
        return self.query(
            f'histogram_quantile(0.95, rate(http_request_duration_seconds_bucket{{service="{service}"}}[1m])) * 1000'
        )

    def get_latency_p50(self, service: str) -> float | None:
        return self.query(
            f'histogram_quantile(0.50, rate(http_request_duration_seconds_bucket{{service="{service}"}}[1m])) * 1000'
        )


class MockTrafficGenerator:
    """
    Generates realistic mock traffic metrics for a service.
    Simulates daily patterns, occasional spikes, and gradual load increases.
    Used when Prometheus is not available.
    """

    def __init__(self, service: str, base_rps: float = 100.0):
        self.service = service
        self.base_rps = base_rps
        self._spike_active = False
        self._spike_multiplier = 1.0

    def trigger_spike(self, multiplier: float = 3.0) -> None:
        """Simulate a traffic spike."""
        self._spike_active = True
        self._spike_multiplier = multiplier
        logger.info(f"[mock] Traffic spike triggered: {multiplier}x on {self.service}")

    def clear_spike(self) -> None:
        self._spike_active = False
        self._spike_multiplier = 1.0

    def generate(self, current_replicas: int = 1) -> ServiceMetrics:
        """Generate realistic service metrics."""
        hour = time.localtime().tm_hour
        # Daily pattern: low at night, peak during day
        time_multiplier = 0.3 + 0.7 * (
            1.0 if 9 <= hour <= 18 else
            0.5 if 7 <= hour <= 21 else
            0.2
        )

        spike_mult = self._spike_multiplier if self._spike_active else 1.0
        rps = self.base_rps * time_multiplier * spike_mult
        rps += random.gauss(0, rps * 0.05)  # 5% noise
        rps = max(0, rps)

        # Error rate increases under high load
        load_factor = rps / (self.base_rps * current_replicas + 1)
        base_error = 0.01
        error_rate = base_error + max(0, (load_factor - 0.8) * 0.1)
        error_rate = min(1.0, error_rate + random.gauss(0, 0.002))

        # Latency increases under high load
        base_latency = 50.0
        latency_p50 = base_latency * (1 + max(0, load_factor - 0.6) * 2)
        latency_p95 = latency_p50 * 2.5
        latency_p99 = latency_p50 * 4.0
        latency_p99 += random.gauss(0, latency_p99 * 0.1)

        # CPU scales with load
        cpu = min(95, 20 + (rps / self.base_rps) * 40 / current_replicas)
        memory = min(90, 30 + random.gauss(0, 5))

        return ServiceMetrics(
            service=self.service,
            rps=round(rps, 2),
            error_rate=round(max(0, error_rate), 4),
            latency_p99=round(max(0, latency_p99), 2),
            latency_p95=round(max(0, latency_p95), 2),
            latency_p50=round(max(0, latency_p50), 2),
            active_connections=int(rps * 0.5),
            cpu_usage=round(cpu, 2),
            memory_usage=round(memory, 2),
            current_replicas=current_replicas,
        )


class MetricsCollector:
    """
    Main metrics collector — tries Prometheus first, falls back to mock.
    Maintains rolling windows for 1m, 5m, 15m averages.
    """

    def __init__(
        self,
        services: list[str],
        use_mock: bool = False,
        base_rps: float = 100.0,
    ):
        self.services = services
        self.use_mock = use_mock
        self.prometheus = PrometheusCollector()
        self.mock_generators = {
            s: MockTrafficGenerator(s, base_rps) for s in services
        }
        self._windows: dict[str, dict[str, RollingWindow]] = {
            s: {
                "1m": RollingWindow(s, MetricType.RPS, 60),
                "5m": RollingWindow(s, MetricType.RPS, 300),
                "15m": RollingWindow(s, MetricType.RPS, 900),
            }
            for s in services
        }
        self._current: dict[str, ServiceMetrics] = {}
        self._replicas: dict[str, int] = {s: 1 for s in services}

    def collect(self, service: str) -> ServiceMetrics:
        """Collect current metrics for a service."""
        replicas = self._replicas.get(service, 1)

        if self.use_mock:
            metrics = self.mock_generators[service].generate(replicas)
        else:
            metrics = self._collect_from_prometheus(service, replicas)

        # Update rolling windows
        if service in self._windows:
            for window in self._windows[service].values():
                window.add(metrics.rps)

        self._current[service] = metrics
        return metrics

    def collect_all(self) -> dict[str, ServiceMetrics]:
        """Collect metrics for all services."""
        return {s: self.collect(s) for s in self.services}

    def get_rolling_average(
        self, service: str, window: str = "5m"
    ) -> float | None:
        """Get rolling RPS average for a service."""
        if service in self._windows and window in self._windows[service]:
            return self._windows[service][window].average()
        return None

    def update_replicas(self, service: str, replicas: int) -> None:
        """Update replica count — affects load simulation."""
        self._replicas[service] = replicas

    def trigger_spike(self, service: str, multiplier: float = 3.0) -> None:
        """Trigger a traffic spike on a service — for simulation."""
        if service in self.mock_generators:
            self.mock_generators[service].trigger_spike(multiplier)

    def clear_spike(self, service: str) -> None:
        if service in self.mock_generators:
            self.mock_generators[service].clear_spike()

    def _collect_from_prometheus(
        self, service: str, replicas: int
    ) -> ServiceMetrics:
        """Try to collect from Prometheus, fall back to mock on failure."""
        rps = self.prometheus.get_rps(service)
        if rps is None:
            logger.debug(f"[collector] Prometheus unavailable, using mock for {service}")
            return self.mock_generators[service].generate(replicas)

        return ServiceMetrics(
            service=service,
            rps=rps or 0.0,
            error_rate=self.prometheus.get_error_rate(service) or 0.0,
            latency_p99=self.prometheus.get_latency_p99(service) or 0.0,
            latency_p95=self.prometheus.get_latency_p95(service) or 0.0,
            latency_p50=self.prometheus.get_latency_p50(service) or 0.0,
            active_connections=0,
            current_replicas=replicas,
        )