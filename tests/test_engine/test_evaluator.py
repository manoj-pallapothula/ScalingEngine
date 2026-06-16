"""Tests for MultiSignalEvaluator."""
import pytest

from scaling.engine.evaluator import MultiSignalEvaluator
from scaling.engine.models import ScalingAction, ScalingReason, ScalingPolicy
from scaling.metrics.models import ServiceMetrics


class TestMultiSignalEvaluator:
    def _make_evaluator(self):
        return MultiSignalEvaluator()

    def _make_policy(self, **kwargs):
        defaults = dict(
            service="payment-service",
            min_replicas=1,
            max_replicas=10,
            target_rps_per_replica=100.0,
            target_latency_p99_ms=300.0,
            max_error_rate=0.05,
            max_cpu_percent=75.0,
            scale_up_threshold=0.8,
            scale_down_threshold=0.4,
            cooldown_seconds=120,
        )
        defaults.update(kwargs)
        return ScalingPolicy(**defaults)

    def _make_metrics(self, **kwargs):
        defaults = dict(
            service="payment-service",
            rps=100.0,
            error_rate=0.01,
            latency_p99=150.0,
            latency_p95=100.0,
            latency_p50=50.0,
            active_connections=50,
            cpu_usage=40.0,
            memory_usage=50.0,
            current_replicas=2,
        )
        defaults.update(kwargs)
        return ServiceMetrics(**defaults)

    def test_hold_when_all_signals_normal(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(
            rps=100.0, error_rate=0.01,
            latency_p99=150.0, cpu_usage=40.0,
            current_replicas=2,
        )
        policy = self._make_policy()
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.HOLD
        assert decision.reason == ScalingReason.STABLE

    def test_scale_up_on_high_rps(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(
            rps=200.0, current_replicas=1
        )
        policy = self._make_policy(target_rps_per_replica=100.0)
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.SCALE_UP
        assert decision.reason == ScalingReason.HIGH_RPS
        assert decision.target_replicas == 2

    def test_scale_up_on_high_error_rate(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(error_rate=0.15)
        policy = self._make_policy(max_error_rate=0.05)
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.SCALE_UP
        assert decision.reason == ScalingReason.HIGH_ERROR_RATE

    def test_scale_up_on_high_latency(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(latency_p99=600.0)
        policy = self._make_policy(target_latency_p99_ms=300.0)
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.SCALE_UP
        assert decision.reason == ScalingReason.HIGH_LATENCY

    def test_scale_up_on_high_cpu(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(cpu_usage=90.0)
        policy = self._make_policy(max_cpu_percent=75.0)
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.SCALE_UP
        assert decision.reason == ScalingReason.HIGH_CPU

    def test_scale_down_on_low_rps(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(
            rps=20.0, current_replicas=5,
            cpu_usage=10.0,
        )
        policy = self._make_policy(
            target_rps_per_replica=100.0,
            scale_down_threshold=0.4,
        )
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.SCALE_DOWN

    def test_hold_at_max_replicas(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(
            rps=1000.0, current_replicas=10
        )
        policy = self._make_policy(max_replicas=10)
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.HOLD
        assert decision.reason == ScalingReason.AT_MAX_REPLICAS

    def test_hold_at_min_replicas(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(
            rps=5.0, current_replicas=1,
            cpu_usage=5.0,
        )
        policy = self._make_policy(min_replicas=1)
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.HOLD
        assert decision.reason == ScalingReason.AT_MIN_REPLICAS

    def test_scale_up_prioritized_over_scale_down(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(
            error_rate=0.15,
            cpu_usage=10.0,
            current_replicas=3,
        )
        policy = self._make_policy()
        decision = evaluator.evaluate(metrics, policy)
        assert decision.action == ScalingAction.SCALE_UP

    def test_confidence_between_0_and_1(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics(rps=200.0, current_replicas=1)
        policy = self._make_policy()
        decision = evaluator.evaluate(metrics, policy)
        assert 0.0 <= decision.confidence <= 1.0

    def test_decision_includes_signals(self):
        evaluator = self._make_evaluator()
        metrics = self._make_metrics()
        policy = self._make_policy()
        decision = evaluator.evaluate(metrics, policy)
        assert "rps" in decision.signals
        assert "error_rate" in decision.signals
        assert "latency_p99" in decision.signals