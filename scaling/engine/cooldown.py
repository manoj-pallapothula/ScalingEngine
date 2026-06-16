"""
Cooldown manager.
Prevents flapping by enforcing a wait period between scale events.
Detects oscillation — repeated up/down scaling in a short window.
"""
from __future__ import annotations

import time
from collections import deque
from typing import Any

from scaling.engine.models import ScalingAction, ScalingEvent
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


class CooldownManager:
    """
    Tracks the last scale event per service and enforces cooldown periods.
    Also detects oscillation — too many scale events in a short window.
    """

    def __init__(
        self,
        default_cooldown_seconds: int = 120,
        oscillation_window_seconds: int = 600,
        oscillation_threshold: int = 3,
    ):
        self.default_cooldown = default_cooldown_seconds
        self.oscillation_window = oscillation_window_seconds
        self.oscillation_threshold = oscillation_threshold
        self._last_scale: dict[str, float] = {}
        self._event_history: dict[str, deque] = {}

    def is_cooling_down(
        self, service: str, cooldown_seconds: int | None = None
    ) -> bool:
        """Returns True if service is still in cooldown period."""
        cooldown = cooldown_seconds or self.default_cooldown
        last = self._last_scale.get(service)
        if last is None:
            return False
        elapsed = time.time() - last
        if elapsed < cooldown:
            remaining = cooldown - elapsed
            logger.debug(
                f"[cooldown] {service} cooling down — "
                f"{remaining:.0f}s remaining"
            )
            return True
        return False

    def remaining_cooldown(
        self, service: str, cooldown_seconds: int | None = None
    ) -> float:
        """Returns seconds remaining in cooldown, 0 if not cooling down."""
        cooldown = cooldown_seconds or self.default_cooldown
        last = self._last_scale.get(service)
        if last is None:
            return 0.0
        remaining = cooldown - (time.time() - last)
        return max(0.0, remaining)

    def record_scale_event(self, service: str, event: ScalingEvent) -> None:
        """Record that a scale event happened — starts cooldown."""
        self._last_scale[service] = event.timestamp
        if service not in self._event_history:
            self._event_history[service] = deque()
        self._event_history[service].append(event)
        self._evict_old_events(service)
        logger.info(
            f"[cooldown] Recorded scale event for {service}: "
            f"{event.action.value} {event.from_replicas}→{event.to_replicas}"
        )

    def is_oscillating(self, service: str) -> bool:
        """
        Returns True if service is oscillating — too many scale events
        in the oscillation window. Signals something is wrong.
        """
        self._evict_old_events(service)
        history = self._event_history.get(service, deque())
        if len(history) < self.oscillation_threshold:
            return False

        # Check for alternating up/down pattern
        recent_actions = [e.action for e in list(history)[-self.oscillation_threshold:]]
        has_up = ScalingAction.SCALE_UP in recent_actions
        has_down = ScalingAction.SCALE_DOWN in recent_actions

        if has_up and has_down:
            logger.warning(
                f"[cooldown] Oscillation detected for {service} — "
                f"{len(history)} events in {self.oscillation_window}s window"
            )
            return True
        return False

    def get_event_count(self, service: str) -> int:
        """Get number of scale events in the oscillation window."""
        self._evict_old_events(service)
        return len(self._event_history.get(service, deque()))

    def reset(self, service: str) -> None:
        """Reset cooldown and history for a service."""
        self._last_scale.pop(service, None)
        self._event_history.pop(service, None)
        logger.info(f"[cooldown] Reset cooldown for {service}")

    def status(self, service: str, cooldown_seconds: int | None = None) -> dict[str, Any]:
        """Get cooldown status for a service."""
        return {
            "service": service,
            "is_cooling_down": self.is_cooling_down(service, cooldown_seconds),
            "remaining_seconds": self.remaining_cooldown(service, cooldown_seconds),
            "is_oscillating": self.is_oscillating(service),
            "event_count": self.get_event_count(service),
        }

    def _evict_old_events(self, service: str) -> None:
        """Remove events outside the oscillation window."""
        if service not in self._event_history:
            return
        cutoff = time.time() - self.oscillation_window
        history = self._event_history[service]
        while history and history[0].timestamp < cutoff:
            history.popleft()