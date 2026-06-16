"""Tests for scaling engine models."""
import time
import pytest

from scaling.engine.models import (
    ScalingAction, ScalingDecision, ScalingEvent,
    ScalingPolicy, ScalingReason
)


class TestScalingPolicy:
    def test_default_policy(self):
        policy = ScalingPolicy(service="payment-service")
        assert policy.min_replicas == 1
        assert policy.max_replicas == 10
        assert policy.target_rps_per_replica == 100.0
        assert policy.cooldown_seconds == 120

    def test_custom_policy(self):
        policy = ScalingPolicy(
            service="auth-service",
            min_replicas=2,
            max_replicas=20,
            target_rps_per_replica=200.0,
            cooldown_seconds=60,
        )
        assert policy.min_replicas == 2
        assert policy.max_replicas == 20
        assert policy.target_rps_per_replica == 200.0

    def test_to_dict(self):
        policy = ScalingPolicy(service="order-service")
        d = policy.to_dict()
        assert d["service"] == "order-service"
        assert "min_replicas" in d
        assert "max_replicas" in d
        assert "target_rps_per_replica" in d
        assert "cooldown_seconds" in d

    def test_from_dict(self):
        data = {
            "service": "payment-service",
            "min_replicas": 2,
            "max_replicas": 15,
            "target_rps_per_replica": 150.0,
            "target_latency_p99_ms": 300.0,
            "max_error_rate": 0.05,
            "max_cpu_percent": 75.0,
            "scale_up_threshold": 0.8,
            "scale_down_threshold": 0.4,
            "cooldown_seconds": 90,
            "scale_up_step": 1,
            "scale_down_step": 1,
        }
        policy = ScalingPolicy.from_dict(data)
        assert policy.service == "payment-service"
        assert policy.min_replicas == 2
        assert policy.max_replicas == 15


class TestScalingDecision:
    def _make_decision(self, action=ScalingAction.SCALE_UP, current=2, target=3):
        return ScalingDecision(
            service="payment-service",
            action=action,
            current_replicas=current,
            target_replicas=target,
            reason=ScalingReason.HIGH_RPS,
            confidence=0.85,
        )

    def test_scale_up_decision(self):
        decision = self._make_decision(
            action=ScalingAction.SCALE_UP, current=2, target=3
        )
        assert decision.action == ScalingAction.SCALE_UP
        assert decision.replica_delta == 1
        assert decision.confidence == 0.85

    def test_scale_down_decision(self):
        decision = self._make_decision(
            action=ScalingAction.SCALE_DOWN, current=3, target=2
        )
        assert decision.action == ScalingAction.SCALE_DOWN
        assert decision.replica_delta == -1

    def test_hold_decision(self):
        decision = self._make_decision(
            action=ScalingAction.HOLD, current=2, target=2
        )
        assert decision.replica_delta == 0

    def test_to_dict(self):
        decision = self._make_decision()
        d = decision.to_dict()
        assert "id" in d
        assert "service" in d
        assert "action" in d
        assert "current_replicas" in d
        assert "target_replicas" in d
        assert "replica_delta" in d
        assert "confidence" in d
        assert "reason" in d


class TestScalingEvent:
    def test_create_event(self):
        event = ScalingEvent(
            service="payment-service",
            action=ScalingAction.SCALE_UP,
            from_replicas=2,
            to_replicas=3,
            reason=ScalingReason.HIGH_RPS,
        )
        assert event.service == "payment-service"
        assert event.action == ScalingAction.SCALE_UP
        assert event.from_replicas == 2
        assert event.to_replicas == 3
        assert event.outcome == "pending"
        assert event.id is not None

    def test_to_dict(self):
        event = ScalingEvent(
            service="auth-service",
            action=ScalingAction.SCALE_DOWN,
            from_replicas=5,
            to_replicas=4,
            reason=ScalingReason.LOW_RPS,
            outcome="success",
        )
        d = event.to_dict()
        assert d["service"] == "auth-service"
        assert d["action"] == "scale_down"
        assert d["from_replicas"] == 5
        assert d["to_replicas"] == 4
        assert d["outcome"] == "success"