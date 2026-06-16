"""
Prediction models.
TrafficForecast — predicted RPS for next N minutes with confidence.
TrafficPattern — learned daily/weekly traffic pattern for a service.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ForecastPoint:
    """A single predicted value at a future timestamp."""
    timestamp: float
    predicted_rps: float
    lower_bound: float
    upper_bound: float
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "predicted_rps": round(self.predicted_rps, 2),
            "lower_bound": round(self.lower_bound, 2),
            "upper_bound": round(self.upper_bound, 2),
            "confidence": round(self.confidence, 3),
        }


@dataclass
class TrafficForecast:
    """
    Predicted traffic for a service over a future time window.
    Contains a series of ForecastPoints and an overall recommendation.
    """
    service: str
    generated_at: float = field(default_factory=time.time)
    horizon_minutes: int = 5
    points: list[ForecastPoint] = field(default_factory=list)
    overall_confidence: float = 0.0
    peak_predicted_rps: float = 0.0
    recommendation: str = "hold"  # hold, scale_up, scale_down
    recommended_replicas: int | None = None
    model_type: str = "linear_regression"

    def should_scale_up(self, threshold_confidence: float = 0.7) -> bool:
        return (
            self.recommendation == "scale_up" and
            self.overall_confidence >= threshold_confidence
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "generated_at": self.generated_at,
            "horizon_minutes": self.horizon_minutes,
            "overall_confidence": round(self.overall_confidence, 3),
            "peak_predicted_rps": round(self.peak_predicted_rps, 2),
            "recommendation": self.recommendation,
            "recommended_replicas": self.recommended_replicas,
            "model_type": self.model_type,
            "points": [p.to_dict() for p in self.points],
            "point_count": len(self.points),
        }


@dataclass
class TrafficPattern:
    """
    Learned traffic pattern for a service.
    Stores hourly averages for each day of the week.
    Used for long-horizon pattern detection.
    """
    service: str
    hourly_averages: dict[str, float] = field(default_factory=dict)
    computed_at: float = field(default_factory=time.time)
    sample_count: int = 0

    def get_expected_rps(self, hour: int, day_of_week: int) -> float | None:
        """Get expected RPS for a specific hour and day."""
        key = f"{day_of_week}:{hour}"
        return self.hourly_averages.get(key)

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": self.service,
            "hourly_averages": self.hourly_averages,
            "computed_at": self.computed_at,
            "sample_count": self.sample_count,
        }