"""
Simulation API routes.
POST /api/v1/simulation/run      — run a traffic simulation
POST /api/v1/simulation/backtest — backtest against historical metrics
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from scaling.api.models import SimulationRequest
from scaling.engine.models import ScalingPolicy
from scaling.simulation.simulator import TrafficSimulator, ScalingSimulator
from scaling.simulation.backtester import Backtester
from scaling.metrics.models import ServiceMetrics
from scaling.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

# Store recent simulation results
_simulation_results: list[dict] = []


@router.post("/simulation/run")
def run_simulation(request: SimulationRequest):
    """
    Run a traffic simulation against the scaling engine.
    Returns full timeline of decisions and replica changes.
    """
    policy = ScalingPolicy(
        service=request.service,
        min_replicas=request.min_replicas,
        max_replicas=request.max_replicas,
        target_rps_per_replica=request.target_rps_per_replica,
        cooldown_seconds=request.cooldown_seconds,
    )

    traffic_sim = TrafficSimulator()
    pattern_map = {
        "gradual_ramp": lambda: traffic_sim.gradual_ramp(
            base_rps=request.base_rps,
            peak_rps=request.peak_rps,
            duration_seconds=request.duration_seconds,
            step_seconds=request.step_seconds,
        ),
        "sudden_spike": lambda: traffic_sim.sudden_spike(
            base_rps=request.base_rps,
            spike_rps=request.peak_rps,
            duration_seconds=request.duration_seconds,
            step_seconds=request.step_seconds,
        ),
        "flash_crowd": lambda: traffic_sim.flash_crowd(
            base_rps=request.base_rps,
            peak_rps=request.peak_rps,
            duration_seconds=request.duration_seconds,
            step_seconds=request.step_seconds,
        ),
        "sine_wave": lambda: traffic_sim.sine_wave(
            base_rps=request.base_rps,
            amplitude=request.peak_rps - request.base_rps,
            duration_seconds=request.duration_seconds,
            step_seconds=request.step_seconds,
        ),
    }

    if request.pattern not in pattern_map:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown pattern: {request.pattern}. "
                   f"Choose from: {list(pattern_map.keys())}"
        )

    pattern = pattern_map[request.pattern]()
    simulator = ScalingSimulator(policy, cooldown_seconds=request.cooldown_seconds)
    result = simulator.run(pattern)

    result_dict = result.to_dict()
    _simulation_results.append(result_dict)

    return result_dict


@router.get("/simulation/results")
def list_simulation_results(limit: int = 10):
    """List recent simulation results."""
    return {
        "results": _simulation_results[-limit:],
        "count": len(_simulation_results),
    }


@router.get("/simulation/patterns")
def list_patterns():
    """List available traffic patterns."""
    return {
        "patterns": [
            {
                "name": "gradual_ramp",
                "description": "Traffic increases smoothly from base to peak",
            },
            {
                "name": "sudden_spike",
                "description": "Traffic suddenly jumps then returns to base",
            },
            {
                "name": "flash_crowd",
                "description": "Traffic spikes sharply then decays rapidly",
            },
            {
                "name": "sine_wave",
                "description": "Sinusoidal pattern simulating daily traffic cycle",
            },
        ]
    }