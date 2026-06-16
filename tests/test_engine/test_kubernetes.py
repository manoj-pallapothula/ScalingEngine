"""Tests for Kubernetes client, mock API, and executor."""
import pytest

from scaling.kubernetes.mock_api import MockKubernetesAPI, MockDeployment
from scaling.kubernetes.client import KubernetesClient
from scaling.kubernetes.executor import ScalingExecutor
from scaling.engine.models import (
    ScalingAction, ScalingDecision, ScalingReason
)


class TestMockKubernetesAPI:
    def _make_api(self):
        return MockKubernetesAPI()

    def test_create_deployment(self):
        api = self._make_api()
        deployment = api.create_deployment("payment-service", replicas=3)
        assert deployment.name == "payment-service"
        assert deployment.replicas == 3

    def test_get_deployment(self):
        api = self._make_api()
        api.create_deployment("payment-service", replicas=2)
        result = api.get_deployment("payment-service")
        assert result is not None
        assert result["metadata"]["name"] == "payment-service"
        assert result["spec"]["replicas"] == 2

    def test_get_deployment_not_found(self):
        api = self._make_api()
        result = api.get_deployment("nonexistent")
        assert result is None

    def test_patch_deployment_replicas(self):
        api = self._make_api()
        api.create_deployment("payment-service", replicas=2)
        result = api.patch_deployment_replicas("payment-service", 5)
        assert result is not None
        assert result["spec"]["replicas"] == 5

    def test_patch_nonexistent_deployment(self):
        api = self._make_api()
        result = api.patch_deployment_replicas("nonexistent", 3)
        assert result is None

    def test_get_replica_count(self):
        api = self._make_api()
        api.create_deployment("auth-service", replicas=4)
        count = api.get_replica_count("auth-service")
        assert count == 4

    def test_get_replica_count_not_found(self):
        api = self._make_api()
        count = api.get_replica_count("nonexistent")
        assert count is None

    def test_list_deployments(self):
        api = self._make_api()
        api.create_deployment("payment-service")
        api.create_deployment("auth-service")
        deployments = api.list_deployments()
        assert len(deployments) == 2

    def test_scale_history_tracked(self):
        api = self._make_api()
        deployment = api.create_deployment("payment-service", replicas=1)
        api.patch_deployment_replicas("payment-service", 3)
        api.patch_deployment_replicas("payment-service", 5)
        assert len(deployment._scale_history) == 2

    def test_request_count(self):
        api = self._make_api()
        api.create_deployment("payment-service")
        api.get_deployment("payment-service")
        api.patch_deployment_replicas("payment-service", 3)
        assert api.request_count() == 2


class TestKubernetesClient:
    def _make_client(self):
        mock_api = MockKubernetesAPI()
        mock_api.create_deployment("payment-service", replicas=2)
        mock_api.create_deployment("auth-service", replicas=3)
        return KubernetesClient(use_mock=True, mock_api=mock_api)

    def test_get_replicas(self):
        client = self._make_client()
        replicas = client.get_replicas("payment-service")
        assert replicas == 2

    def test_get_replicas_not_found(self):
        client = self._make_client()
        replicas = client.get_replicas("nonexistent")
        assert replicas is None

    def test_set_replicas(self):
        client = self._make_client()
        success = client.set_replicas("payment-service", 5)
        assert success is True
        assert client.get_replicas("payment-service") == 5

    def test_set_replicas_not_found(self):
        client = self._make_client()
        success = client.set_replicas("nonexistent", 3)
        assert success is False

    def test_get_deployment(self):
        client = self._make_client()
        deployment = client.get_deployment("payment-service")
        assert deployment is not None
        assert deployment["metadata"]["name"] == "payment-service"

    def test_list_deployments(self):
        client = self._make_client()
        deployments = client.list_deployments()
        assert len(deployments) == 2

    def test_register_service(self):
        client = KubernetesClient(use_mock=True)
        client.register_service("new-service", initial_replicas=3)
        assert client.get_replicas("new-service") == 3


class TestScalingExecutor:
    def _make_executor(self, dry_run=False):
        mock_api = MockKubernetesAPI()
        mock_api.create_deployment("payment-service", replicas=2)
        client = KubernetesClient(use_mock=True, mock_api=mock_api)
        return ScalingExecutor(client, dry_run=dry_run), client

    def _make_decision(
        self,
        action=ScalingAction.SCALE_UP,
        current=2,
        target=3,
    ):
        return ScalingDecision(
            service="payment-service",
            action=action,
            current_replicas=current,
            target_replicas=target,
            reason=ScalingReason.HIGH_RPS,
            confidence=0.9,
        )

    def test_execute_scale_up(self):
        executor, client = self._make_executor()
        decision = self._make_decision(
            action=ScalingAction.SCALE_UP, current=2, target=3
        )
        event = executor.execute(decision)
        assert event.outcome == "success"
        assert client.get_replicas("payment-service") == 3

    def test_execute_scale_down(self):
        executor, client = self._make_executor()
        decision = self._make_decision(
            action=ScalingAction.SCALE_DOWN, current=2, target=1
        )
        event = executor.execute(decision)
        assert event.outcome == "success"
        assert client.get_replicas("payment-service") == 1

    def test_execute_hold_skipped(self):
        executor, client = self._make_executor()
        decision = self._make_decision(
            action=ScalingAction.HOLD, current=2, target=2
        )
        event = executor.execute(decision)
        assert event.outcome == "skipped"
        assert client.get_replicas("payment-service") == 2

    def test_dry_run_does_not_scale(self):
        executor, client = self._make_executor(dry_run=True)
        decision = self._make_decision(
            action=ScalingAction.SCALE_UP, current=2, target=5
        )
        event = executor.execute(decision)
        assert event.outcome == "dry_run"
        assert client.get_replicas("payment-service") == 2

    def test_execute_service_not_found(self):
        executor, _ = self._make_executor()
        decision = ScalingDecision(
            service="nonexistent",
            action=ScalingAction.SCALE_UP,
            current_replicas=1,
            target_replicas=2,
            reason=ScalingReason.HIGH_RPS,
            confidence=0.9,
        )
        event = executor.execute(decision)
        assert event.outcome == "failed"

    def test_execution_log(self):
        executor, _ = self._make_executor()
        decision = self._make_decision()
        executor.execute(decision)
        log = executor.get_execution_log()
        assert len(log) == 1
        assert log[0]["service"] == "payment-service"
        assert log[0]["outcome"] == "success"

    def test_enable_disable_dry_run(self):
        executor, _ = self._make_executor()
        executor.enable_dry_run()
        assert executor.dry_run is True
        executor.disable_dry_run()
        assert executor.dry_run is False

    def test_execute_batch(self):
        executor, client = self._make_executor()
        decisions = [
            self._make_decision(
                action=ScalingAction.SCALE_UP, current=2, target=3
            ),
            self._make_decision(
                action=ScalingAction.HOLD, current=3, target=3
            ),
        ]
        events = executor.execute_batch(decisions)
        assert len(events) == 1
        assert events[0].outcome == "success"