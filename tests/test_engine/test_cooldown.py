"""Tests for CooldownManager."""
import time
import pytest

from scaling.engine.cooldown import CooldownManager
from scaling.engine.models import (
    ScalingAction, ScalingEvent, ScalingReason
)


class TestCooldownManager:
    def _make_manager(self, cooldown=120):
        return CooldownManager(
            default_cooldown_seconds=cooldown,
            oscillation_window_seconds=600,
            oscillation_threshold=3,
        )

    def _make_event(self, service="payment-service", action=ScalingAction.SCALE_UP):
        return ScalingEvent(
            service=service,
            action=action,
            from_replicas=2,
            to_replicas=3,
            reason=ScalingReason.HIGH_RPS,
            timestamp=time.time(),
        )

    def test_not_cooling_down_initially(self):
        manager = self._make_manager()
        assert manager.is_cooling_down("payment-service") is False

    def test_cooling_down_after_scale_event(self):
        manager = self._make_manager(cooldown=120)
        event = self._make_event()
        manager.record_scale_event("payment-service", event)
        assert manager.is_cooling_down("payment-service") is True

    def test_not_cooling_down_after_cooldown_expires(self):
        manager = self._make_manager(cooldown=1)
        event = self._make_event()
        event.timestamp = time.time() - 2
        manager._last_scale["payment-service"] = event.timestamp
        assert manager.is_cooling_down("payment-service", cooldown_seconds=1) is False

    def test_remaining_cooldown(self):
        manager = self._make_manager(cooldown=120)
        event = self._make_event()
        manager.record_scale_event("payment-service", event)
        remaining = manager.remaining_cooldown("payment-service", cooldown_seconds=120)
        assert remaining > 0
        assert remaining <= 120

    def test_remaining_cooldown_zero_when_not_cooling(self):
        manager = self._make_manager()
        remaining = manager.remaining_cooldown("payment-service")
        assert remaining == 0.0

    def test_no_oscillation_with_few_events(self):
        manager = self._make_manager()
        event = self._make_event(action=ScalingAction.SCALE_UP)
        manager.record_scale_event("payment-service", event)
        assert manager.is_oscillating("payment-service") is False

    def test_oscillation_detected_with_alternating_events(self):
        manager = self._make_manager()
        for i in range(2):
            up = self._make_event(action=ScalingAction.SCALE_UP)
            manager.record_scale_event("payment-service", up)
            down = self._make_event(action=ScalingAction.SCALE_DOWN)
            manager.record_scale_event("payment-service", down)
        assert manager.is_oscillating("payment-service") is True

    def test_reset_clears_cooldown(self):
        manager = self._make_manager()
        event = self._make_event()
        manager.record_scale_event("payment-service", event)
        assert manager.is_cooling_down("payment-service") is True
        manager.reset("payment-service")
        assert manager.is_cooling_down("payment-service") is False

    def test_event_count(self):
        manager = self._make_manager()
        for _ in range(3):
            event = self._make_event()
            manager.record_scale_event("payment-service", event)
        assert manager.get_event_count("payment-service") == 3

    def test_status_dict(self):
        manager = self._make_manager()
        status = manager.status("payment-service")
        assert "service" in status
        assert "is_cooling_down" in status
        assert "remaining_seconds" in status
        assert "is_oscillating" in status
        assert "event_count" in status

    def test_different_services_independent(self):
        manager = self._make_manager()
        event = self._make_event(service="payment-service")
        manager.record_scale_event("payment-service", event)
        assert manager.is_cooling_down("payment-service") is True
        assert manager.is_cooling_down("auth-service") is False