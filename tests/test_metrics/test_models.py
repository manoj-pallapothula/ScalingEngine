"""Tests for traffic metrics models."""
import time
import pytest

from scaling.metrics.models import (
    TrafficMetric, ServiceMetrics, MetricType, RollingWindow
)


class TestTrafficMetric:
    def test_create_metric(self):
        metric = TrafficMetric(
            service="payment-service",
            metric_type=MetricType.RPS,
            value=150.0,
        )
        assert metric.service == "payment-service"
        assert metric.metric_type == MetricType.RPS
        assert metric.value == 150.0
        assert metric.id is not None
        assert metric.timestamp is not None

    def test_to_dict(self):
        metric = TrafficMetric(
            service="auth-service",
            metric_type=MetricType.ERROR_RATE,
            value=0.02,
        )
        d = metric.to_dict()
        assert d["service"] == "auth-service"
        assert d["metric_type"] == "error_rate"
        assert d["value"] == 0.02
        assert "id" in d
        assert "timestamp" in d

    def test_from_dict(self):
        data = {
            "service": "order-service",
            "metric_type": "latency_p99",
            "value": 245.5,
            "timestamp": time.time(),
        }
        metric = TrafficMetric.from_dict(data)
        assert metric.service == "order-service"
        assert metric.metric_type == MetricType.LATENCY_P99
        assert metric.value == 245.5

    def test_metric_types(self):
        for mt in MetricType:
            metric = TrafficMetric(
                service="test", metric_type=mt, value=1.0
            )
            assert metric.metric_type == mt


class TestServiceMetrics:
    def _make_metrics(self, **kwargs):
        defaults = dict(
            service="payment-service",
            rps=100.0,
            error_rate=0.02,
            latency_p99=200.0,
            latency_p95=150.0,
            latency_p50=80.0,
            active_connections=50,
            cpu_usage=45.0,
            memory_usage=60.0,
            current_replicas=3,
        )
        defaults.update(kwargs)
        return ServiceMetrics(**defaults)

    def test_is_healthy_true(self):
        metrics = self._make_metrics(
            error_rate=0.02, latency_p99=200.0, cpu_usage=45.0
        )
        assert metrics.is_healthy() is True

    def test_is_healthy_false_high_error_rate(self):
        metrics = self._make_metrics(error_rate=0.10)
        assert metrics.is_healthy() is False

    def test_is_healthy_false_high_latency(self):
        metrics = self._make_metrics(latency_p99=600.0)
        assert metrics.is_healthy() is False

    def test_is_healthy_false_high_cpu(self):
        metrics = self._make_metrics(cpu_usage=90.0)
        assert metrics.is_healthy() is False

    def test_rps_per_replica(self):
        metrics = self._make_metrics(rps=300.0, current_replicas=3)
        assert metrics.rps_per_replica() == 100.0

    def test_rps_per_replica_zero_replicas(self):
        metrics = self._make_metrics(rps=100.0, current_replicas=0)
        assert metrics.rps_per_replica() == 0.0

    def test_to_dict(self):
        metrics = self._make_metrics()
        d = metrics.to_dict()
        assert d["service"] == "payment-service"
        assert d["rps"] == 100.0
        assert d["error_rate"] == 0.02
        assert "rps_per_replica" in d
        assert "is_healthy" in d


class TestRollingWindow:
    def test_add_and_average(self):
        window = RollingWindow("svc", MetricType.RPS, window_seconds=60)
        window.add(100.0)
        window.add(200.0)
        window.add(300.0)
        assert window.average() == pytest.approx(200.0)

    def test_empty_window_returns_none(self):
        window = RollingWindow("svc", MetricType.RPS, window_seconds=60)
        assert window.average() is None

    def test_latest(self):
        window = RollingWindow("svc", MetricType.RPS, window_seconds=60)
        window.add(100.0)
        window.add(200.0)
        assert window.latest() == 200.0

    def test_evicts_old_values(self):
        window = RollingWindow("svc", MetricType.RPS, window_seconds=1)
        old_ts = time.time() - 10
        window.values.append((old_ts, 999.0))
        window.add(50.0)
        assert window.count() == 1
        assert window.average() == pytest.approx(50.0)

    def test_count(self):
        window = RollingWindow("svc", MetricType.RPS, window_seconds=60)
        for i in range(5):
            window.add(float(i))
        assert window.count() == 5