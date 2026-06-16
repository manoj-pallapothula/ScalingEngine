"""
Simulation engine.
TrafficSimulator — generates realistic traffic patterns.
ScalingSimulator — runs the scaling engine against simulated traffic.
"""
from __future__ import annotations

import time
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from scaling.engine.models import ScalingDecision, ScalingPolicy
from scaling.engine.orchestrator import ScalingOrchestrator
from scaling.engine.cooldown import CooldownManager
from scaling.metrics.models import ServiceMetrics
from scaling.metrics.collector import MetricsCollector
from scaling.kubernetes.client import KubernetesClient
from scaling.kubernetes.executor import ScalingExecutor
from scaling.prediction.forecaster import TimeSeriesForecaster
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class TrafficPattern:
    """A generated traffic pattern — series of (timestamp, rps) points."""
    name: str
    points: list[tuple[float, float]] = field(default_factory=list)
    duration_seconds: int = 0
    peak_rps: float = 0.0
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "duration_seconds": self.duration_seconds,
            "peak_rps": self.peak_rps,
            "point_count": len(self.points),
            "points": [
                {"timestamp": ts, "rps": round(rps, 2)}
                for ts, rps in self.points
            ],
        }


@dataclass
class SimulationStep:
    """One step in a simulation — metrics snapshot + scaling decision."""
    step: int
    timestamp: float
    rps: float
    replicas: int
    decision: ScalingDecision
    metrics: ServiceMetrics

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "timestamp": self.timestamp,
            "rps": round(self.rps, 2),
            "replicas": self.replicas,
            "decision": self.decision.to_dict(),
        }


@dataclass
class SimulationResult:
    """Complete result of a simulation run."""
    service: str
    pattern_name: str
    steps: list[SimulationStep] = field(default_factory=list)
    total_scale_ups: int = 0
    total_scale_downs: int = 0
    max_replicas_reached: int = 0
    min_replicas: int = 0
    duration_seconds: float = 0.0
    started_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "pattern_name": self.pattern_name,
            "total_scale_ups": self.total_scale_ups,
            "total_scale_downs": self.total_scale_downs,
            "max_replicas_reached": self.max_replicas_reached,
            "min_replicas": self.min_replicas,
            "duration_seconds": round(self.duration_seconds, 2),
            "step_count": len(self.steps),
            "steps": [s.to_dict() for s in self.steps],
        }


class TrafficSimulator:
    """
    Generates realistic traffic patterns for simulation.
    Patterns: gradual ramp, sudden spike, flash crowd, sine wave, step.
    """

    def gradual_ramp(
        self,
        base_rps: float = 50.0,
        peak_rps: float = 300.0,
        duration_seconds: int = 1800,
        step_seconds: int = 60,
        noise_factor: float = 0.05,
    ) -> TrafficPattern:
        """Traffic increases smoothly from base to peak over duration."""
        points = []
        now = time.time()
        steps = duration_seconds // step_seconds

        for i in range(steps):
            ts = now + i * step_seconds
            progress = i / steps
            rps = base_rps + (peak_rps - base_rps) * progress
            noise = np.random.normal(0, rps * noise_factor)
            points.append((ts, max(0, rps + noise)))

        return TrafficPattern(
            name="gradual_ramp",
            description=f"Gradual ramp from {base_rps} to {peak_rps} RPS over {duration_seconds//60}min",
            points=points,
            duration_seconds=duration_seconds,
            peak_rps=peak_rps,
        )

    def sudden_spike(
        self,
        base_rps: float = 50.0,
        spike_rps: float = 500.0,
        spike_at_second: int = 300,
        duration_seconds: int = 1800,
        step_seconds: int = 60,
    ) -> TrafficPattern:
        """Traffic suddenly jumps at spike_at_second then returns to base."""
        points = []
        now = time.time()
        steps = duration_seconds // step_seconds

        for i in range(steps):
            ts = now + i * step_seconds
            elapsed = i * step_seconds
            if elapsed >= spike_at_second and elapsed < spike_at_second + 300:
                rps = spike_rps
            else:
                rps = base_rps
            noise = np.random.normal(0, rps * 0.05)
            points.append((ts, max(0, rps + noise)))

        return TrafficPattern(
            name="sudden_spike",
            description=f"Sudden spike to {spike_rps} RPS at {spike_at_second//60}min",
            points=points,
            duration_seconds=duration_seconds,
            peak_rps=spike_rps,
        )

    def flash_crowd(
        self,
        base_rps: float = 50.0,
        peak_rps: float = 400.0,
        duration_seconds: int = 1800,
        step_seconds: int = 60,
    ) -> TrafficPattern:
        """Traffic spikes sharply then drops immediately — flash crowd pattern."""
        points = []
        now = time.time()
        steps = duration_seconds // step_seconds
        peak_step = steps // 3

        for i in range(steps):
            ts = now + i * step_seconds
            if i <= peak_step:
                rps = base_rps + (peak_rps - base_rps) * (i / peak_step)
            else:
                decay = math.exp(-(i - peak_step) * 0.15)
                rps = base_rps + (peak_rps - base_rps) * decay
            noise = np.random.normal(0, rps * 0.05)
            points.append((ts, max(0, rps + noise)))

        return TrafficPattern(
            name="flash_crowd",
            description=f"Flash crowd peak at {peak_rps} RPS then rapid decay",
            points=points,
            duration_seconds=duration_seconds,
            peak_rps=peak_rps,
        )

    def sine_wave(
        self,
        base_rps: float = 100.0,
        amplitude: float = 80.0,
        period_seconds: int = 3600,
        duration_seconds: int = 7200,
        step_seconds: int = 60,
    ) -> TrafficPattern:
        """Sinusoidal traffic pattern — daily cycle simulation."""
        points = []
        now = time.time()
        steps = duration_seconds // step_seconds

        for i in range(steps):
            ts = now + i * step_seconds
            elapsed = i * step_seconds
            rps = base_rps + amplitude * math.sin(
                2 * math.pi * elapsed / period_seconds
            )
            noise = np.random.normal(0, rps * 0.03)
            points.append((ts, max(0, rps + noise)))

        return TrafficPattern(
            name="sine_wave",
            description=f"Sinusoidal pattern base={base_rps} amplitude={amplitude}",
            points=points,
            duration_seconds=duration_seconds,
            peak_rps=base_rps + amplitude,
        )


class ScalingSimulator:
    """
    Runs the scaling engine against simulated traffic step by step.
    Records every decision and replica change for visualization.
    """

    def __init__(
        self,
        policy: ScalingPolicy,
        cooldown_seconds: int = 30,
    ):
        self.policy = policy
        self.orchestrator = ScalingOrchestrator(
            policies={policy.service: policy},
            cooldown_seconds=cooldown_seconds,
        )
        self.k8s = KubernetesClient(use_mock=True)
        self.k8s.register_service(
            policy.service,
            initial_replicas=policy.min_replicas,
        )
        self.executor = ScalingExecutor(self.k8s, dry_run=False)
        self.forecaster = TimeSeriesForecaster(horizon_minutes=5)

    def run(self, pattern: TrafficPattern) -> SimulationResult:
        """Run simulation against a traffic pattern."""
        result = SimulationResult(
            service=self.policy.service,
            pattern_name=pattern.name,
        )
        current_replicas = self.policy.min_replicas
        start_time = time.time()

        for step, (ts, rps) in enumerate(pattern.points):
            metrics = ServiceMetrics(
                service=self.policy.service,
                rps=rps,
                error_rate=self._estimate_error_rate(rps, current_replicas),
                latency_p99=self._estimate_latency(rps, current_replicas),
                latency_p95=self._estimate_latency(rps, current_replicas) * 0.7,
                latency_p50=self._estimate_latency(rps, current_replicas) * 0.3,
                cpu_usage=self._estimate_cpu(rps, current_replicas),
                memory_usage=50.0,
                current_replicas=current_replicas,
                timestamp=ts,
            )

            self.forecaster.add_metrics(metrics)
            decision = self.orchestrator.evaluate(metrics)

            if decision.action.value in ("scale_up", "scale_down"):
                event = self.executor.execute(decision)
                if event.outcome == "success":
                    self.orchestrator.record_execution(decision)
                    current_replicas = decision.target_replicas
                    self.k8s.set_replicas(self.policy.service, current_replicas)

                    if decision.action.value == "scale_up":
                        result.total_scale_ups += 1
                    else:
                        result.total_scale_downs += 1

            result.steps.append(SimulationStep(
                step=step,
                timestamp=ts,
                rps=rps,
                replicas=current_replicas,
                decision=decision,
                metrics=metrics,
            ))

            result.max_replicas_reached = max(
                result.max_replicas_reached, current_replicas
            )

        result.min_replicas = min(s.replicas for s in result.steps) if result.steps else 0
        result.duration_seconds = time.time() - start_time
        logger.info(
            f"[simulator] Simulation complete: {pattern.name} "
            f"scale_ups={result.total_scale_ups} "
            f"scale_downs={result.total_scale_downs} "
            f"max_replicas={result.max_replicas_reached}"
        )
        return result

    def _estimate_error_rate(self, rps: float, replicas: int) -> float:
        capacity = self.policy.target_rps_per_replica * replicas
        load_factor = rps / max(capacity, 1)
        return min(0.5, max(0, (load_factor - 0.9) * 0.3))

    def _estimate_latency(self, rps: float, replicas: int) -> float:
        capacity = self.policy.target_rps_per_replica * replicas
        load_factor = rps / max(capacity, 1)
        base_latency = 50.0
        return base_latency * (1 + max(0, load_factor - 0.7) * 3)

    def _estimate_cpu(self, rps: float, replicas: int) -> float:
        capacity = self.policy.target_rps_per_replica * replicas
        load_factor = rps / max(capacity, 1)
        return min(95, 20 + load_factor * 60)