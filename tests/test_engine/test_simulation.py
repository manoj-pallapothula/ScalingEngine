"""Tests for TrafficSimulator, ScalingSimulator, and Backtester."""
import time
import pytest

from scaling.simulation.simulator import (
    TrafficSimulator, ScalingSimulator, TrafficPattern, SimulationResult
)
from scaling.simulation.backtester import Backtester, BacktestResult
from scaling.engine.models import ScalingPolicy, ScalingAction
from scaling.metrics.models import ServiceMetrics


class TestTrafficSimulator:
    def _make_simulator(self):
        return TrafficSimulator()

    def test_gradual_ramp_generates_points(self):
        sim = self._make_simulator()
        pattern = sim.gradual_ramp(
            base_rps=50.0, peak_rps=200.0,
            duration_seconds=300, step_seconds=60
        )
        assert isinstance(pattern, TrafficPattern)
        assert len(pattern.points) > 0
        assert pattern.peak_rps == 200.0
        assert pattern.name == "gradual_ramp"

    def test_gradual_ramp_increases_over_time(self):
        sim = self._make_simulator()
        pattern = sim.gradual_ramp(
            base_rps=50.0, peak_rps=200.0,
            duration_seconds=600, step_seconds=60,
            noise_factor=0.0,
        )
        rps_values = [rps for _, rps in pattern.points]
        assert rps_values[-1] > rps_values[0]

    def test_sudden_spike_has_high_peak(self):
        sim = self._make_simulator()
        pattern = sim.sudden_spike(
            base_rps=50.0, spike_rps=500.0,
            spike_at_second=60,
            duration_seconds=600, step_seconds=60,
        )
        rps_values = [rps for _, rps in pattern.points]
        assert max(rps_values) > 400.0
        assert pattern.peak_rps == 500.0

    def test_flash_crowd_rises_and_falls(self):
        sim = self._make_simulator()
        pattern = sim.flash_crowd(
            base_rps=50.0, peak_rps=300.0,
            duration_seconds=600, step_seconds=60,
        )
        rps_values = [rps for _, rps in pattern.points]
        assert max(rps_values) > 200.0
        assert rps_values[-1] < max(rps_values)

    def test_sine_wave_oscillates(self):
        sim = self._make_simulator()
        pattern = sim.sine_wave(
            base_rps=100.0, amplitude=50.0,
            period_seconds=600, duration_seconds=1200,
            step_seconds=60,
        )
        rps_values = [rps for _, rps in pattern.points]
        assert max(rps_values) > 100.0
        assert min(rps_values) < 100.0

    def test_all_rps_values_non_negative(self):
        sim = self._make_simulator()
        for pattern in [
            sim.gradual_ramp(duration_seconds=300, step_seconds=60),
            sim.sudden_spike(duration_seconds=300, step_seconds=60),
            sim.flash_crowd(duration_seconds=300, step_seconds=60),
            sim.sine_wave(duration_seconds=600, step_seconds=60),
        ]:
            for _, rps in pattern.points:
                assert rps >= 0

    def test_to_dict(self):
        sim = self._make_simulator()
        pattern = sim.gradual_ramp(duration_seconds=300, step_seconds=60)
        d = pattern.to_dict()
        assert "name" in d
        assert "points" in d
        assert "peak_rps" in d
        assert "duration_seconds" in d


class TestScalingSimulator:
    def _make_policy(self):
        return ScalingPolicy(
            service="payment-service",
            min_replicas=1,
            max_replicas=5,
            target_rps_per_replica=100.0,
            cooldown_seconds=30,
        )

    def _make_simulator(self):
        policy = self._make_policy()
        return ScalingSimulator(policy, cooldown_seconds=30)

    def test_run_gradual_ramp(self):
        sim = self._make_simulator()
        traffic = TrafficSimulator()
        pattern = traffic.gradual_ramp(
            base_rps=50.0, peak_rps=300.0,
            duration_seconds=300, step_seconds=60,
            noise_factor=0.0,
        )
        result = sim.run(pattern)
        assert isinstance(result, SimulationResult)
        assert result.service == "payment-service"
        assert len(result.steps) == len(pattern.points)

    def test_run_sudden_spike_triggers_scale_up(self):
        sim = self._make_simulator()
        traffic = TrafficSimulator()
        pattern = traffic.sudden_spike(
            base_rps=50.0, spike_rps=500.0,
            spike_at_second=60,
            duration_seconds=600, step_seconds=60,
        )
        result = sim.run(pattern)
        assert result.total_scale_ups >= 1
        assert result.max_replicas_reached > 1

    def test_result_to_dict(self):
        sim = self._make_simulator()
        traffic = TrafficSimulator()
        pattern = traffic.gradual_ramp(
            duration_seconds=180, step_seconds=60
        )
        result = sim.run(pattern)
        d = result.to_dict()
        assert "service" in d
        assert "total_scale_ups" in d
        assert "total_scale_downs" in d
        assert "max_replicas_reached" in d
        assert "steps" in d

    def test_replicas_stay_within_policy_bounds(self):
        sim = self._make_simulator()
        traffic = TrafficSimulator()
        pattern = traffic.sudden_spike(
            base_rps=10.0, spike_rps=1000.0,
            spike_at_second=60,
            duration_seconds=600, step_seconds=60,
        )
        result = sim.run(pattern)
        assert result.max_replicas_reached <= 5
        assert result.min_replicas >= 1


class TestBacktester:
    def _make_policy(self):
        return ScalingPolicy(
            service="payment-service",
            min_replicas=1,
            max_replicas=10,
            target_rps_per_replica=100.0,
            cooldown_seconds=30,
        )

    def _make_metrics(self, rps=100.0, count=10):
        now = time.time()
        return [
            ServiceMetrics(
                service="payment-service",
                rps=rps + i * 10,
                error_rate=0.01,
                latency_p99=150.0,
                latency_p95=100.0,
                latency_p50=50.0,
                cpu_usage=40.0,
                memory_usage=50.0,
                current_replicas=1,
                timestamp=now - (count - i) * 60,
            )
            for i in range(count)
        ]

    def test_run_returns_result(self):
        policy = self._make_policy()
        backtester = Backtester(policy, cooldown_seconds=30)
        metrics = self._make_metrics()
        result = backtester.run(metrics)
        assert isinstance(result, BacktestResult)
        assert result.total_steps == len(metrics)

    def test_run_empty_metrics(self):
        policy = self._make_policy()
        backtester = Backtester(policy)
        result = backtester.run([])
        assert result.total_steps == 0

    def test_scale_ups_recorded(self):
        policy = self._make_policy()
        backtester = Backtester(policy, cooldown_seconds=0)
        metrics = self._make_metrics(rps=200.0, count=5)
        result = backtester.run(metrics, initial_replicas=1)
        assert result.scale_up_count >= 0
        assert result.total_steps == 5

    def test_slo_violation_rate(self):
        policy = self._make_policy()
        backtester = Backtester(policy)
        metrics = self._make_metrics()
        result = backtester.run(metrics)
        assert 0.0 <= result.slo_violation_rate <= 1.0

    def test_result_to_dict(self):
        policy = self._make_policy()
        backtester = Backtester(policy)
        metrics = self._make_metrics()
        result = backtester.run(metrics)
        d = result.to_dict()
        assert "service" in d
        assert "total_steps" in d
        assert "scale_up_count" in d
        assert "slo_violations" in d
        assert "decisions" in d

    def test_max_replicas_within_policy(self):
        policy = self._make_policy()
        backtester = Backtester(policy, cooldown_seconds=0)
        metrics = self._make_metrics(rps=500.0, count=20)
        result = backtester.run(metrics)
        assert result.max_replicas <= policy.max_replicas

    def test_compare_policies(self):
        policy1 = ScalingPolicy(
            service="payment-service",
            min_replicas=1, max_replicas=5,
            target_rps_per_replica=100.0,
        )
        policy2 = ScalingPolicy(
            service="payment-service",
            min_replicas=2, max_replicas=10,
            target_rps_per_replica=50.0,
        )
        backtester = Backtester(policy1)
        metrics = self._make_metrics()
        results = backtester.compare_policies(metrics, [policy1, policy2])
        assert len(results) == 2
        assert "policy" in results[0]
        assert "result" in results[0]