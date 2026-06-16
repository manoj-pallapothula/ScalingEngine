"""
Multi-signal evaluator.
Each traffic signal votes independently for scale up, down, or hold.
The evaluator picks the strongest signal and produces a ScalingDecision.
"""
from __future__ import annotations

from typing import Any

from scaling.engine.models import (
    ScalingAction, ScalingDecision, ScalingPolicy, ScalingReason
)
from scaling.metrics.models import ServiceMetrics
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


class SignalVote:
    """A single signal's vote for a scaling action."""
    def __init__(
        self,
        action: ScalingAction,
        reason: ScalingReason,
        confidence: float,
        details: str = "",
    ):
        self.action = action
        self.reason = reason
        self.confidence = confidence
        self.details = details


class MultiSignalEvaluator:
    """
    Evaluates all traffic signals and produces a scaling decision.
    Each signal votes independently — the strongest vote wins.
    """

    def evaluate(
        self,
        metrics: ServiceMetrics,
        policy: ScalingPolicy,
    ) -> ScalingDecision:
        """Evaluate metrics against policy and return a scaling decision."""
        votes: list[SignalVote] = []

        # Collect votes from each signal
        votes.extend(self._evaluate_rps(metrics, policy))
        votes.extend(self._evaluate_error_rate(metrics, policy))
        votes.extend(self._evaluate_latency(metrics, policy))
        votes.extend(self._evaluate_cpu(metrics, policy))

        # Pick winning vote
        decision = self._pick_decision(votes, metrics, policy)

        logger.info(
            f"[evaluator] {metrics.service}: {decision.action.value} "
            f"({decision.reason.value}, confidence={decision.confidence:.2f}) "
            f"{decision.current_replicas}→{decision.target_replicas}"
        )
        return decision

    def _evaluate_rps(
        self, metrics: ServiceMetrics, policy: ScalingPolicy
    ) -> list[SignalVote]:
        votes = []
        rps_per_replica = metrics.rps_per_replica()
        target = policy.target_rps_per_replica

        if rps_per_replica > target * policy.scale_up_threshold:
            confidence = min(1.0, rps_per_replica / target)
            votes.append(SignalVote(
                action=ScalingAction.SCALE_UP,
                reason=ScalingReason.HIGH_RPS,
                confidence=confidence,
                details=f"RPS/replica={rps_per_replica:.1f} > target={target}",
            ))
        elif rps_per_replica < target * policy.scale_down_threshold:
            confidence = min(1.0, 1.0 - (rps_per_replica / target))
            votes.append(SignalVote(
                action=ScalingAction.SCALE_DOWN,
                reason=ScalingReason.LOW_RPS,
                confidence=confidence,
                details=f"RPS/replica={rps_per_replica:.1f} < threshold={target * policy.scale_down_threshold:.1f}",
            ))
        return votes

    def _evaluate_error_rate(
        self, metrics: ServiceMetrics, policy: ScalingPolicy
    ) -> list[SignalVote]:
        votes = []
        if metrics.error_rate > policy.max_error_rate:
            confidence = min(1.0, metrics.error_rate / policy.max_error_rate)
            votes.append(SignalVote(
                action=ScalingAction.SCALE_UP,
                reason=ScalingReason.HIGH_ERROR_RATE,
                confidence=confidence,
                details=f"error_rate={metrics.error_rate:.3f} > max={policy.max_error_rate}",
            ))
        return votes

    def _evaluate_latency(
        self, metrics: ServiceMetrics, policy: ScalingPolicy
    ) -> list[SignalVote]:
        votes = []
        if metrics.latency_p99 > policy.target_latency_p99_ms:
            confidence = min(1.0, metrics.latency_p99 / policy.target_latency_p99_ms)
            votes.append(SignalVote(
                action=ScalingAction.SCALE_UP,
                reason=ScalingReason.HIGH_LATENCY,
                confidence=confidence,
                details=f"p99={metrics.latency_p99:.0f}ms > target={policy.target_latency_p99_ms}ms",
            ))
        return votes

    def _evaluate_cpu(
        self, metrics: ServiceMetrics, policy: ScalingPolicy
    ) -> list[SignalVote]:
        votes = []
        if metrics.cpu_usage > policy.max_cpu_percent:
            confidence = min(1.0, metrics.cpu_usage / policy.max_cpu_percent)
            votes.append(SignalVote(
                action=ScalingAction.SCALE_UP,
                reason=ScalingReason.HIGH_CPU,
                confidence=confidence,
                details=f"cpu={metrics.cpu_usage:.1f}% > max={policy.max_cpu_percent}%",
            ))
        elif metrics.cpu_usage < policy.max_cpu_percent * 0.3:
            confidence = min(1.0, 1.0 - (metrics.cpu_usage / policy.max_cpu_percent))
            votes.append(SignalVote(
                action=ScalingAction.SCALE_DOWN,
                reason=ScalingReason.LOW_CPU,
                confidence=confidence,
                details=f"cpu={metrics.cpu_usage:.1f}% < threshold={policy.max_cpu_percent * 0.3:.1f}%",
            ))
        return votes

    def _pick_decision(
        self,
        votes: list[SignalVote],
        metrics: ServiceMetrics,
        policy: ScalingPolicy,
    ) -> ScalingDecision:
        """Pick the winning vote and translate it to a ScalingDecision."""
        current = metrics.current_replicas

        if not votes:
            return ScalingDecision(
                service=metrics.service,
                action=ScalingAction.HOLD,
                current_replicas=current,
                target_replicas=current,
                reason=ScalingReason.STABLE,
                confidence=1.0,
                signals=metrics.to_dict(),
                message="All signals within normal range",
            )

        # Scale up votes take priority — prefer availability over efficiency
        scale_up_votes = [v for v in votes if v.action == ScalingAction.SCALE_UP]
        scale_down_votes = [v for v in votes if v.action == ScalingAction.SCALE_DOWN]

        if scale_up_votes:
            best = max(scale_up_votes, key=lambda v: v.confidence)
            target = min(policy.max_replicas, current + policy.scale_up_step)
            if target == current:
                return ScalingDecision(
                    service=metrics.service,
                    action=ScalingAction.HOLD,
                    current_replicas=current,
                    target_replicas=current,
                    reason=ScalingReason.AT_MAX_REPLICAS,
                    confidence=1.0,
                    signals=metrics.to_dict(),
                    message=f"Already at max replicas ({policy.max_replicas})",
                )
            return ScalingDecision(
                service=metrics.service,
                action=ScalingAction.SCALE_UP,
                current_replicas=current,
                target_replicas=target,
                reason=best.reason,
                confidence=best.confidence,
                signals=metrics.to_dict(),
                message=best.details,
            )

        if scale_down_votes:
            best = max(scale_down_votes, key=lambda v: v.confidence)
            target = max(policy.min_replicas, current - policy.scale_down_step)
            if target == current:
                return ScalingDecision(
                    service=metrics.service,
                    action=ScalingAction.HOLD,
                    current_replicas=current,
                    target_replicas=current,
                    reason=ScalingReason.AT_MIN_REPLICAS,
                    confidence=1.0,
                    signals=metrics.to_dict(),
                    message=f"Already at min replicas ({policy.min_replicas})",
                )
            return ScalingDecision(
                service=metrics.service,
                action=ScalingAction.SCALE_DOWN,
                current_replicas=current,
                target_replicas=target,
                reason=best.reason,
                confidence=best.confidence,
                signals=metrics.to_dict(),
                message=best.details,
            )

        return ScalingDecision(
            service=metrics.service,
            action=ScalingAction.HOLD,
            current_replicas=current,
            target_replicas=current,
            reason=ScalingReason.STABLE,
            confidence=1.0,
            signals=metrics.to_dict(),
            message="All signals within normal range",
        )