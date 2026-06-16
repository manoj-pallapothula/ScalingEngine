"""
Scaling executor.
Applies ScalingDecisions to Kubernetes deployments.
Supports dry-run mode for safe testing.
"""
from __future__ import annotations

import time
from typing import Any

from scaling.engine.models import (
    ScalingAction, ScalingDecision, ScalingEvent, ScalingReason
)
from scaling.kubernetes.client import KubernetesClient
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


class ScalingExecutor:
    """
    Applies scaling decisions to Kubernetes.
    In dry-run mode, logs decisions without executing them.
    """

    def __init__(
        self,
        k8s_client: KubernetesClient,
        dry_run: bool = False,
    ):
        self.k8s = k8s_client
        self.dry_run = dry_run
        self._execution_log: list[dict[str, Any]] = []

    def execute(self, decision: ScalingDecision) -> ScalingEvent:
        """
        Execute a scaling decision.
        Returns a ScalingEvent with the outcome.
        """
        if decision.action == ScalingAction.HOLD:
            return self._make_event(decision, outcome="skipped")

        # Verify current state matches decision
        current = self.k8s.get_replicas(decision.service)
        if current is None:
            logger.warning(
                f"[executor] Service not found in Kubernetes: {decision.service}"
            )
            return self._make_event(decision, outcome="failed")

        if current != decision.current_replicas:
            logger.warning(
                f"[executor] Replica mismatch for {decision.service}: "
                f"expected {decision.current_replicas}, got {current} — "
                f"updating decision target"
            )

        if self.dry_run:
            logger.info(
                f"[executor] DRY RUN: would scale {decision.service} "
                f"{decision.current_replicas}→{decision.target_replicas} "
                f"({decision.reason.value})"
            )
            event = self._make_event(decision, outcome="dry_run")
            self._log_execution(decision, event)
            return event

        # Execute the scale
        success = self.k8s.set_replicas(decision.service, decision.target_replicas)
        outcome = "success" if success else "failed"

        if success:
            logger.info(
                f"[executor] Scaled {decision.service}: "
                f"{decision.current_replicas}→{decision.target_replicas} "
                f"({decision.reason.value})"
            )
        else:
            logger.error(
                f"[executor] Failed to scale {decision.service}: "
                f"{decision.current_replicas}→{decision.target_replicas}"
            )

        event = self._make_event(decision, outcome=outcome)
        self._log_execution(decision, event)
        return event

    def execute_batch(
        self, decisions: list[ScalingDecision]
    ) -> list[ScalingEvent]:
        """Execute multiple scaling decisions."""
        events = []
        for decision in decisions:
            if decision.action != ScalingAction.HOLD:
                event = self.execute(decision)
                events.append(event)
        return events

    def get_execution_log(self) -> list[dict[str, Any]]:
        """Get the history of all execution attempts."""
        return self._execution_log

    def enable_dry_run(self) -> None:
        self.dry_run = True
        logger.info("[executor] Dry-run mode enabled")

    def disable_dry_run(self) -> None:
        self.dry_run = False
        logger.info("[executor] Dry-run mode disabled — live scaling active")

    def _make_event(
        self, decision: ScalingDecision, outcome: str
    ) -> ScalingEvent:
        return ScalingEvent(
            service=decision.service,
            action=decision.action,
            from_replicas=decision.current_replicas,
            to_replicas=decision.target_replicas,
            reason=decision.reason,
            decision_id=decision.id,
            outcome=outcome,
            timestamp=time.time(),
        )

    def _log_execution(
        self, decision: ScalingDecision, event: ScalingEvent
    ) -> None:
        self._execution_log.append({
            "decision_id": decision.id,
            "service": decision.service,
            "action": decision.action.value,
            "from_replicas": decision.current_replicas,
            "to_replicas": decision.target_replicas,
            "outcome": event.outcome,
            "timestamp": event.timestamp,
        })