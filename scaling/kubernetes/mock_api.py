"""
Mock Kubernetes API.
Simulates a real Kubernetes cluster in memory.
The KubernetesClient talks to this exactly the same way as a real cluster.
"""
from __future__ import annotations

import time
from typing import Any

from scaling.utils.logger import get_logger

logger = get_logger(__name__)


class MockDeployment:
    """A fake Kubernetes Deployment."""

    def __init__(
        self,
        name: str,
        namespace: str = "default",
        replicas: int = 1,
        image: str = "nginx:latest",
    ):
        self.name = name
        self.namespace = namespace
        self.replicas = replicas
        self.ready_replicas = replicas
        self.image = image
        self.created_at = time.time()
        self.updated_at = time.time()
        self._scale_history: list[dict] = []

    def scale(self, replicas: int) -> None:
        """Scale the deployment to N replicas."""
        old = self.replicas
        self.replicas = replicas
        self.ready_replicas = replicas
        self.updated_at = time.time()
        self._scale_history.append({
            "from": old,
            "to": replicas,
            "timestamp": self.updated_at,
        })
        logger.info(
            f"[mock-k8s] Scaled {self.namespace}/{self.name}: "
            f"{old} → {replicas}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {
                "name": self.name,
                "namespace": self.namespace,
            },
            "spec": {
                "replicas": self.replicas,
                "template": {
                    "spec": {
                        "containers": [{"image": self.image}]
                    }
                },
            },
            "status": {
                "replicas": self.replicas,
                "readyReplicas": self.ready_replicas,
                "updatedReplicas": self.replicas,
            },
        }


class MockKubernetesAPI:
    """
    In-memory Kubernetes API.
    Supports GET and PATCH for Deployments.
    """

    def __init__(self):
        self._deployments: dict[str, MockDeployment] = {}
        self._request_log: list[dict] = []

    def create_deployment(
        self,
        name: str,
        namespace: str = "default",
        replicas: int = 1,
        image: str = "nginx:latest",
    ) -> MockDeployment:
        """Register a deployment with the mock API."""
        key = f"{namespace}/{name}"
        deployment = MockDeployment(name, namespace, replicas, image)
        self._deployments[key] = deployment
        logger.info(f"[mock-k8s] Created deployment {key} with {replicas} replicas")
        return deployment

    def get_deployment(
        self, name: str, namespace: str = "default"
    ) -> dict[str, Any] | None:
        """Get deployment spec — equivalent to kubectl get deployment."""
        key = f"{namespace}/{name}"
        self._log_request("GET", key)
        deployment = self._deployments.get(key)
        return deployment.to_dict() if deployment else None

    def patch_deployment_replicas(
        self,
        name: str,
        replicas: int,
        namespace: str = "default",
    ) -> dict[str, Any] | None:
        """Scale deployment — equivalent to kubectl scale deployment."""
        key = f"{namespace}/{name}"
        self._log_request("PATCH", key, {"replicas": replicas})
        deployment = self._deployments.get(key)
        if not deployment:
            logger.warning(f"[mock-k8s] Deployment not found: {key}")
            return None
        deployment.scale(replicas)
        return deployment.to_dict()

    def list_deployments(
        self, namespace: str = "default"
    ) -> list[dict[str, Any]]:
        """List all deployments in a namespace."""
        return [
            d.to_dict()
            for key, d in self._deployments.items()
            if key.startswith(f"{namespace}/")
        ]

    def get_replica_count(
        self, name: str, namespace: str = "default"
    ) -> int | None:
        """Get current replica count for a deployment."""
        deployment = self._deployments.get(f"{namespace}/{name}")
        return deployment.replicas if deployment else None

    def request_count(self) -> int:
        return len(self._request_log)

    def _log_request(
        self,
        method: str,
        key: str,
        body: dict | None = None,
    ) -> None:
        self._request_log.append({
            "method": method,
            "key": key,
            "body": body,
            "timestamp": time.time(),
        })