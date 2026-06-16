"""Tests for MetricsCollector and MockTrafficGenerator."""
import time
import pytest
from unittest.mock import MagicMock, patch

from scaling.metrics.collector import (
    MetricsCollector, MockTrafficGenerator, PrometheusCollector
)
from scaling.metrics.models import ServiceMetrics


class TestMockTrafficGenerator:
    def test_generates_service_metrics(self):
        gen = MockTrafficGenerator("payment-service", base_rps=100.0)
        metrics = gen.generate(current_replicas=2)
        assert isinstance(metrics, ServiceMetrics)
        assert metrics.service == "payment-service"
        assert metrics.rps >= 0
        assert 0 <= metrics.error_rate <= 1.0
        assert metrics.latency_p99 >= 0
        assert metrics.current_replicas == 2

    def test_spike_increases_rps(self):
        gen = MockTrafficGenerator("payment-service", base_rps=100.0)
        normal = gen.generate(current_replicas=1)
        gen.trigger_spike(multiplier=3.0)
        spiked = gen.generate(current_replicas=1)
        assert spiked.rps > normal.rps

    def test_clear_spike(self):
        gen = MockTrafficGenerator("payment-service", base_rps=100.0)
        gen.trigger_spike(multiplier=5.0)
        gen.clear_spike()
        assert gen._spike_active is False
        assert gen._spike_multiplier == 1.0

    def test_error_rate_increases_under_load(self):
        gen = MockTrafficGenerator("payment-service", base_rps=10.0)
        gen.trigger_spike(multiplier=20.0)
        metrics = gen.generate(current_replicas=1)
        assert metrics.error_rate > 0.01

    def test_latency_p99_higher_than_p50(self):
        gen = MockTrafficGenerator("payment-service", base_rps=100.0)
        metrics = gen.generate(current_replicas=1)
        assert metrics.latency_p99 >= metrics.latency_p50

    def test_cpu_scales_with_load(self):
        gen = MockTrafficGenerator("payment-service", base_rps=100.0)
        low_load = gen.generate(current_replicas=10)
        high_load = gen.generate(current_replicas=1)
        assert high_load.cpu_usage >= low_load.cpu_usage


class TestMetricsCollector:
    def _make_collector(self, services=None):
        return MetricsCollector(
            services=services or ["payment-service", "auth-service"],
            use_mock=True,
            base_rps=100.0,
        )

    def test_collect_returns_metrics(self):
        collector = self._make_collector()
        metrics = collector.collect("payment-service")
        assert isinstance(metrics, ServiceMetrics)
        assert metrics.service == "payment-service"

    def test_collect_all(self):
        collector = self._make_collector()
        all_metrics = collector.collect_all()
        assert "payment-service" in all_metrics
        assert "auth-service" in all_metrics
        assert len(all_metrics) == 2

    def test_rolling_window_updated_after_collect(self):
        collector = self._make_collector()
        collector.collect("payment-service")
        collector.collect("payment-service")
        avg = collector.get_rolling_average("payment-service", "1m")
        assert avg is not None
        assert avg > 0

    def test_update_replicas(self):
        collector = self._make_collector()
        collector.update_replicas("payment-service", 5)
        assert collector._replicas["payment-service"] == 5

    def test_trigger_and_clear_spike(self):
        collector = self._make_collector()
        collector.trigger_spike("payment-service", multiplier=3.0)
        assert collector.mock_generators["payment-service"]._spike_active is True
        collector.clear_spike("payment-service")
        assert collector.mock_generators["payment-service"]._spike_active is False

    def test_get_rolling_average_no_data(self):
        collector = self._make_collector(services=["new-service"])
        avg = collector.get_rolling_average("new-service", "5m")
        assert avg is None

    def test_collect_stores_current(self):
        collector = self._make_collector()
        metrics = collector.collect("payment-service")
        assert "payment-service" in collector._current
        assert collector._current["payment-service"].service == "payment-service"


class TestPrometheusCollector:
    def test_query_returns_none_on_failure(self):
        collector = PrometheusCollector(prometheus_url="http://localhost:9999")
        result = collector.query('up')
        assert result is None

    def test_get_rps_returns_none_when_prometheus_down(self):
        collector = PrometheusCollector(prometheus_url="http://localhost:9999")
        result = collector.get_rps("payment-service")
        assert result is None