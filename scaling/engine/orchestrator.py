"""
Scaling orchestrator.
Ties together the evaluator, cooldown manager, and policy.
Main entry point — call evaluate() to get a scaling decision.
"""
from __future__ import annotations

import time
from typing import Any

from scaling.engine.models import (
    ScalingAction, ScalingDecision, ScalingEvent,
    ScalingPolicy, ScalingReason
)
from scaling.engine.evaluator import MultiSignalEvaluator
from scaling.engine.cooldown import CooldownManager
from scaling.metrics.models import ServiceMetrics
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


class ScalingOrchestrator:
    """
    Main scaling engine entry point.
    Evaluates metrics, checks cooldown, detects oscillation,
    and produces a final scaling decision.
    """

    def __init__(
        self,
        policies: dict[str, ScalingPolicy] | None = None,
        cooldown_seconds: int = 120,
    ):
        self.policies = policies or {}
        self.evaluator = MultiSignalEvaluator()
        self.cooldown = CooldownManager(
            default_cooldown_seconds=cooldown_seconds
        )
        self._decision_history: list[ScalingDecision] = []
        self._event_history: list[ScalingEvent] = []

    def add_policy(self, policy: ScalingPolicy) -> None:
        """Register a scaling policy for a service."""
        self.policies[policy.service] = policy
        logger.info(
            f"[orchestrator] Policy added for {policy.service}: "
            f"min={policy.min_replicas} max={policy.max_replicas} "
            f"target_rps={policy.target_rps_per_replica}"
        )

    def evaluate(self, metrics: ServiceMetrics) -> ScalingDecision:
        """
        Main evaluation loop for one service.
        Returns a ScalingDecision — may be HOLD if cooldown active.
        """
        service = metrics.service
        policy = self.policies.get(service) or ScalingPolicy(service=service)

        # Check oscillation first
        if self.cooldown.is_oscillating(service):
            decision = ScalingDecision(
                service=service,
                action=ScalingAction.HOLD,
                current_replicas=metrics.current_replicas,
                target_replicas=metrics.current_replicas,
                reason=ScalingReason.OSCILLATION_DETECTED,
                confidence=1.0,
                signals=metrics.to_dict(),
                message="Oscillation detected — manual review required",
            )
            self._decision_history.append(decision)
            return decision

        # Check cooldown
        if self.cooldown.is_cooling_down(service, policy.cooldown_seconds):
            remaining = self.cooldown.remaining_cooldown(
                service, policy.cooldown_seconds
            )
            decision = ScalingDecision(
                service=service,
                action=ScalingAction.HOLD,
                current_replicas=metrics.current_replicas,
                target_replicas=metrics.current_replicas,
                reason=ScalingReason.COOLDOWN_ACTIVE,
                confidence=1.0,
                signals=metrics.to_dict(),
                message=f"Cooldown active — {remaining:.0f}s remaining",
            )
            self._decision_history.append(decision)
            return decision

        # Run multi-signal evaluation
        decision = self.evaluator.evaluate(metrics, policy)
        self._decision_history.append(decision)

        return decision

    def record_execution(
        self,
        decision: ScalingDecision,
        outcome: str = "success",
    ) -> ScalingEvent:
        """
        Record that a scaling decision was executed.
        Starts the cooldown timer.
        """
        event = ScalingEvent(
            service=decision.service,
            action=decision.action,
            from_replicas=decision.current_replicas,
            to_replicas=decision.target_replicas,
            reason=decision.reason,
            decision_id=decision.id,
            outcome=outcome,
        )
        self.cooldown.record_scale_event(decision.service, event)
        self._event_history.append(event)
        logger.info(
            f"[orchestrator] Executed: {decision.service} "
            f"{decision.action.value} "
            f"{decision.current_replicas}→{decision.target_replicas} "
            f"({outcome})"
        )
        return event

    def get_decisions(
        self,
        service: str | None = None,
        limit: int = 20,
    ) -> list[ScalingDecision]:
        """Get recent scaling decisions."""
        decisions = self._decision_history
        if service:
            decisions = [d for d in decisions if d.service == service]
        return decisions[-limit:]

    def get_events(
        self,
        service: str | None = None,
        limit: int = 20,
    ) -> list[ScalingEvent]:
        """Get recent scaling events (executed decisions)."""
        events = self._event_history
        if service:
            events = [e for e in events if e.service == service]
        return events[-limit:]

    def get_status(self, service: str) -> dict[str, Any]:
        """Get current status for a service."""
        policy = self.policies.get(service)
        cooldown_status = self.cooldown.status(
            service,
            policy.cooldown_seconds if policy else None,
        )
        recent_decisions = self.get_decisions(service, limit=5)
        return {
            "service": service,
            "policy": policy.to_dict() if policy else None,
            "cooldown": cooldown_status,
            "recent_decisions": [d.to_dict() for d in recent_decisions],
            "total_decisions": len([
                d for d in self._decision_history
                if d.service == service
            ]),
        }

    def reset_service(self, service: str) -> None:
        """Reset cooldown and history for a service."""
        self.cooldown.reset(service)
        logger.info(f"[orchestrator] Reset service: {service}")