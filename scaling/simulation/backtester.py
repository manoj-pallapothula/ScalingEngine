"""
Backtester.
Replays historical traffic through the scaling engine.
Evaluates whether the engine would have made correct decisions.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from scaling.engine.models import ScalingAction, ScalingPolicy
from scaling.engine.orchestrator import ScalingOrchestrator
from scaling.metrics.models import ServiceMetrics
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class BacktestResult:
    """Result of backtesting the scaling engine against historical data."""
    service: str
    start_time: float
    end_time: float
    total_steps: int = 0
    scale_up_count: int = 0
    scale_down_count: int = 0
    hold_count: int = 0
    max_replicas: int = 0
    min_replicas: int = 0
    avg_replicas: float = 0.0
    slo_violations: int = 0
    decisions: list[dict[str, Any]] = field(default_factory=list)

    @property
    def duration_seconds(self) -> float:
        return self.end_time - self.start_time

    @property
    def slo_violation_rate(self) -> float:
        if self.total_steps == 0:
            return 0.0
        return self.slo_violations / self.total_steps

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_seconds": round(self.duration_seconds, 2),
            "total_steps": self.total_steps,
            "scale_up_count": self.scale_up_count,
            "scale_down_count": self.scale_down_count,
            "hold_count": self.hold_count,
            "max_replicas": self.max_replicas,
            "min_replicas": self.min_replicas,
            "avg_replicas": round(self.avg_replicas, 2),
            "slo_violations": self.slo_violations,
            "slo_violation_rate": round(self.slo_violation_rate, 4),
            "decisions": self.decisions,
        }


class Backtester:
    """
    Replays historical ServiceMetrics through the scaling engine.
    Records decisions and evaluates engine performance.
    """

    def __init__(self, policy: ScalingPolicy, cooldown_seconds: int = 60):
        self.policy = policy
        self.orchestrator = ScalingOrchestrator(
            policies={policy.service: policy},
            cooldown_seconds=cooldown_seconds,
        )

    def run(
        self,
        historical_metrics: list[ServiceMetrics],
        initial_replicas: int = 1,
    ) -> BacktestResult:
        """
        Replay historical metrics through the scaling engine.
        Simulates what would have happened if the engine was live.
        """
        if not historical_metrics:
            return BacktestResult(
                service=self.policy.service,
                start_time=time.time(),
                end_time=time.time(),
            )

        current_replicas = initial_replicas
        replica_counts = []
        result = BacktestResult(
            service=self.policy.service,
            start_time=historical_metrics[0].timestamp,
            end_time=historical_metrics[-1].timestamp,
        )

        for metrics in historical_metrics:
            # Update replica count in metrics snapshot
            metrics.current_replicas = current_replicas
            decision = self.orchestrator.evaluate(metrics)
            result.total_steps += 1

            if decision.action == ScalingAction.SCALE_UP:
                result.scale_up_count += 1
                self.orchestrator.record_execution(decision)
                current_replicas = decision.target_replicas

            elif decision.action == ScalingAction.SCALE_DOWN:
                result.scale_down_count += 1
                self.orchestrator.record_execution(decision)
                current_replicas = decision.target_replicas

            else:
                result.hold_count += 1

            # Check SLO violations
            if not metrics.is_healthy(
                max_error_rate=self.policy.max_error_rate,
                max_latency_p99=self.policy.target_latency_p99_ms,
                max_cpu=self.policy.max_cpu_percent,
            ):
                result.slo_violations += 1

            replica_counts.append(current_replicas)
            result.decisions.append({
                "timestamp": metrics.timestamp,
                "rps": metrics.rps,
                "replicas": current_replicas,
                "action": decision.action.value,
                "reason": decision.reason.value,
            })

        if replica_counts:
            result.max_replicas = max(replica_counts)
            result.min_replicas = min(replica_counts)
            result.avg_replicas = sum(replica_counts) / len(replica_counts)

        logger.info(
            f"[backtester] Complete: {result.total_steps} steps, "
            f"scale_ups={result.scale_up_count} "
            f"scale_downs={result.scale_down_count} "
            f"slo_violations={result.slo_violations}"
        )
        return result

    def compare_policies(
        self,
        historical_metrics: list[ServiceMetrics],
        policies: list[ScalingPolicy],
    ) -> list[dict[str, Any]]:
        """
        Compare multiple scaling policies against the same traffic.
        Useful for tuning — find the policy with fewest SLO violations.
        """
        results = []
        for policy in policies:
            backtester = Backtester(policy, cooldown_seconds=60)
            metrics_copy = [
                ServiceMetrics(**{
                    k: v for k, v in m.__dict__.items()
                })
                for m in historical_metrics
            ]
            result = backtester.run(metrics_copy)
            results.append({
                "policy": policy.to_dict(),
                "result": result.to_dict(),
            })
        return results