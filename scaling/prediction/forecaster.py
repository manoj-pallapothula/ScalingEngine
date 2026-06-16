"""
Traffic forecaster.
Uses linear regression on recent RPS history to predict future load.
Recommends scaling up before traffic arrives — not after.
"""
from __future__ import annotations

import time
from typing import Any

import numpy as np
from sklearn.linear_model import LinearRegression

from scaling.prediction.models import (
    ForecastPoint, TrafficForecast, TrafficPattern
)
from scaling.metrics.models import ServiceMetrics
from scaling.utils.logger import get_logger

logger = get_logger(__name__)

MIN_SAMPLES_FOR_FORECAST = 5
DEFAULT_HORIZON_MINUTES = 5
DEFAULT_STEP_SECONDS = 60


class TimeSeriesForecaster:
    """
    Forecasts future RPS using linear regression on recent history.
    Short-horizon (5-15 min) linear regression works well for traffic
    because ramp-up/ramp-down patterns are approximately linear.
    """

    def __init__(
        self,
        horizon_minutes: int = DEFAULT_HORIZON_MINUTES,
        step_seconds: int = DEFAULT_STEP_SECONDS,
        history_minutes: int = 30,
    ):
        self.horizon_minutes = horizon_minutes
        self.step_seconds = step_seconds
        self.history_minutes = history_minutes
        self._history: dict[str, list[tuple[float, float]]] = {}

    def add_observation(
        self, service: str, rps: float, timestamp: float | None = None
    ) -> None:
        """Add a new RPS observation for a service."""
        ts = timestamp or time.time()
        if service not in self._history:
            self._history[service] = []
        self._history[service].append((ts, rps))
        self._evict_old(service)

    def add_metrics(self, metrics: ServiceMetrics) -> None:
        """Add observation from a ServiceMetrics snapshot."""
        self.add_observation(metrics.service, metrics.rps, metrics.timestamp)

    def forecast(
        self,
        service: str,
        target_rps_per_replica: float = 100.0,
        current_replicas: int = 1,
    ) -> TrafficForecast | None:
        """
        Forecast future RPS for a service.
        Returns None if not enough history to forecast.
        """
        history = self._get_recent_history(service)
        if len(history) < MIN_SAMPLES_FOR_FORECAST:
            logger.debug(
                f"[forecaster] Not enough history for {service}: "
                f"{len(history)} samples, need {MIN_SAMPLES_FOR_FORECAST}"
            )
            return None

        timestamps = np.array([ts for ts, _ in history])
        rps_values = np.array([rps for _, rps in history])

        # Normalize timestamps to seconds from first observation
        t0 = timestamps[0]
        X = (timestamps - t0).reshape(-1, 1)
        y = rps_values

        # Fit linear regression
        model = LinearRegression()
        model.fit(X, y)

        # Calculate R² — how well the line fits the data
        r_squared = model.score(X, y)
        confidence = max(0.0, min(1.0, r_squared))

        # Generate forecast points
        now = time.time()
        horizon_seconds = self.horizon_minutes * 60
        future_points = []

        for i in range(0, horizon_seconds + 1, self.step_seconds):
            future_ts = now + i
            future_X = np.array([[future_ts - t0]])
            predicted = float(model.predict(future_X)[0])
            predicted = max(0.0, predicted)

            # Confidence interval based on residual std
            residuals = y - model.predict(X).flatten()
            std = float(np.std(residuals))
            z = 1.96  # 95% confidence interval

            future_points.append(ForecastPoint(
                timestamp=future_ts,
                predicted_rps=predicted,
                lower_bound=max(0.0, predicted - z * std),
                upper_bound=predicted + z * std,
                confidence=confidence,
            ))

        peak_rps = max(p.predicted_rps for p in future_points)
        target_total_rps = target_rps_per_replica * current_replicas

        # Recommend scaling if peak predicted RPS exceeds 80% of capacity
        if peak_rps > target_total_rps * 0.8 and confidence >= 0.5:
            needed_replicas = int(np.ceil(peak_rps / target_rps_per_replica))
            recommendation = "scale_up"
            recommended_replicas = max(current_replicas + 1, needed_replicas)
        elif peak_rps < target_total_rps * 0.3 and confidence >= 0.5:
            needed_replicas = max(1, int(np.ceil(peak_rps / target_rps_per_replica)))
            recommendation = "scale_down"
            recommended_replicas = needed_replicas
        else:
            recommendation = "hold"
            recommended_replicas = current_replicas

        forecast = TrafficForecast(
            service=service,
            horizon_minutes=self.horizon_minutes,
            points=future_points,
            overall_confidence=round(confidence, 3),
            peak_predicted_rps=round(peak_rps, 2),
            recommendation=recommendation,
            recommended_replicas=recommended_replicas,
            model_type="linear_regression",
        )

        logger.info(
            f"[forecaster] {service}: peak={peak_rps:.1f} RPS "
            f"confidence={confidence:.2f} recommendation={recommendation}"
        )
        return forecast

    def get_pattern(self, service: str) -> TrafficPattern | None:
        """
        Learn the hourly traffic pattern for a service.
        Returns None if not enough history.
        """
        history = self._history.get(service, [])
        if not history:
            return None

        hourly: dict[str, list[float]] = {}
        for ts, rps in history:
            t = time.localtime(ts)
            key = f"{t.tm_wday}:{t.tm_hour}"
            if key not in hourly:
                hourly[key] = []
            hourly[key].append(rps)

        averages = {k: float(np.mean(v)) for k, v in hourly.items()}

        return TrafficPattern(
            service=service,
            hourly_averages=averages,
            sample_count=len(history),
        )

    def sample_count(self, service: str) -> int:
        """Get number of observations for a service."""
        return len(self._history.get(service, []))

    def _get_recent_history(
        self, service: str
    ) -> list[tuple[float, float]]:
        """Get recent observations within the history window."""
        self._evict_old(service)
        return self._history.get(service, [])

    def _evict_old(self, service: str) -> None:
        """Remove observations outside the history window."""
        if service not in self._history:
            return
        cutoff = time.time() - (self.history_minutes * 60)
        self._history[service] = [
            (ts, rps)
            for ts, rps in self._history[service]
            if ts >= cutoff
        ]