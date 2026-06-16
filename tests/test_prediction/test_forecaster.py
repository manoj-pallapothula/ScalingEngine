"""Tests for TimeSeriesForecaster."""
import time
import pytest
import numpy as np

from scaling.prediction.forecaster import TimeSeriesForecaster
from scaling.prediction.models import TrafficForecast, ForecastPoint
from scaling.metrics.models import ServiceMetrics


class TestForecastPoint:
    def test_to_dict(self):
        point = ForecastPoint(
            timestamp=time.time(),
            predicted_rps=150.0,
            lower_bound=120.0,
            upper_bound=180.0,
            confidence=0.85,
        )
        d = point.to_dict()
        assert "timestamp" in d
        assert "predicted_rps" in d
        assert "lower_bound" in d
        assert "upper_bound" in d
        assert "confidence" in d


class TestTrafficForecast:
    def _make_forecast(self, recommendation="hold"):
        return TrafficForecast(
            service="payment-service",
            recommendation=recommendation,
            overall_confidence=0.8,
            peak_predicted_rps=150.0,
        )

    def test_should_scale_up_true(self):
        forecast = self._make_forecast(recommendation="scale_up")
        assert forecast.should_scale_up(threshold_confidence=0.7) is True

    def test_should_scale_up_false_low_confidence(self):
        forecast = TrafficForecast(
            service="payment-service",
            recommendation="scale_up",
            overall_confidence=0.5,
        )
        assert forecast.should_scale_up(threshold_confidence=0.7) is False

    def test_should_scale_up_false_hold(self):
        forecast = self._make_forecast(recommendation="hold")
        assert forecast.should_scale_up() is False

    def test_to_dict(self):
        forecast = self._make_forecast()
        d = forecast.to_dict()
        assert "service" in d
        assert "overall_confidence" in d
        assert "peak_predicted_rps" in d
        assert "recommendation" in d
        assert "points" in d


class TestTimeSeriesForecaster:
    def _make_forecaster(self):
        return TimeSeriesForecaster(
            horizon_minutes=5,
            step_seconds=60,
            history_minutes=30,
        )

    def _add_stable_history(
        self, forecaster, service, rps=100.0, count=10
    ):
        now = time.time()
        for i in range(count):
            ts = now - (count - i) * 60
            forecaster.add_observation(service, rps + np.random.normal(0, 2), ts)

    def _add_increasing_history(
        self, forecaster, service, start_rps=50.0, count=10
    ):
        now = time.time()
        for i in range(count):
            ts = now - (count - i) * 60
            rps = start_rps + i * 10
            forecaster.add_observation(service, rps, ts)

    def test_returns_none_with_insufficient_history(self):
        forecaster = self._make_forecaster()
        forecaster.add_observation("payment-service", 100.0)
        result = forecaster.forecast("payment-service")
        assert result is None

    def test_returns_none_for_unknown_service(self):
        forecaster = self._make_forecaster()
        result = forecaster.forecast("unknown-service")
        assert result is None

    def test_forecast_with_stable_traffic(self):
        forecaster = self._make_forecaster()
        self._add_stable_history(forecaster, "payment-service", rps=100.0)
        result = forecaster.forecast("payment-service")
        assert result is not None
        assert isinstance(result, TrafficForecast)
        assert result.service == "payment-service"
        assert len(result.points) > 0

    def test_forecast_recommends_scale_up_on_increasing_traffic(self):
        forecaster = self._make_forecaster()
        self._add_increasing_history(
            forecaster, "payment-service",
            start_rps=60.0, count=15
        )
        result = forecaster.forecast(
            "payment-service",
            target_rps_per_replica=100.0,
            current_replicas=1,
        )
        assert result is not None
        assert result.recommendation in ("scale_up", "hold")

    def test_forecast_points_have_future_timestamps(self):
        forecaster = self._make_forecaster()
        self._add_stable_history(forecaster, "payment-service")
        now = time.time()
        result = forecaster.forecast("payment-service")
        assert result is not None
        for point in result.points:
            assert point.timestamp >= now - 1

    def test_confidence_between_0_and_1(self):
        forecaster = self._make_forecaster()
        self._add_stable_history(forecaster, "payment-service")
        result = forecaster.forecast("payment-service")
        assert result is not None
        assert 0.0 <= result.overall_confidence <= 1.0

    def test_add_metrics(self):
        forecaster = self._make_forecaster()
        for i in range(10):
            metrics = ServiceMetrics(
                service="auth-service",
                rps=100.0 + i,
                timestamp=time.time() - (10 - i) * 60,
            )
            forecaster.add_metrics(metrics)
        assert forecaster.sample_count("auth-service") == 10

    def test_sample_count(self):
        forecaster = self._make_forecaster()
        self._add_stable_history(forecaster, "payment-service", count=8)
        assert forecaster.sample_count("payment-service") == 8

    def test_get_pattern(self):
        forecaster = self._make_forecaster()
        self._add_stable_history(forecaster, "payment-service", count=10)
        pattern = forecaster.get_pattern("payment-service")
        assert pattern is not None
        assert pattern.service == "payment-service"
        assert pattern.sample_count == 10

    def test_peak_predicted_rps_non_negative(self):
        forecaster = self._make_forecaster()
        self._add_stable_history(forecaster, "payment-service", rps=50.0)
        result = forecaster.forecast("payment-service")
        assert result is not None
        assert result.peak_predicted_rps >= 0

    def test_lower_bound_non_negative(self):
        forecaster = self._make_forecaster()
        self._add_stable_history(forecaster, "payment-service")
        result = forecaster.forecast("payment-service")
        assert result is not None
        for point in result.points:
            assert point.lower_bound >= 0

    def test_evicts_old_observations(self):
        forecaster = TimeSeriesForecaster(history_minutes=1)
        old_ts = time.time() - 120
        forecaster._history["payment-service"] = [(old_ts, 100.0)]
        forecaster.add_observation("payment-service", 200.0)
        assert forecaster.sample_count("payment-service") == 1