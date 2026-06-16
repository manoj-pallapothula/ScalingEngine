"""
Kubernetes client.
Reads replica counts and patches Deployments.
Works against real Kubernetes API or MockKubernetesAPI.
"""
from __future__ import annotations

from typing import Any

import requests

from scaling.kubernetes.mock_api import MockKubernetesAPI
from scaling.utils.config import settings
from scaling.utils.logger import get_logger

logger = get_logger(__name__)


class KubernetesClient:
    """
    Talks to Kubernetes API to read and update Deployments.
    Uses mock API when use_mock=True — no real cluster needed.
    """

    def __init__(
        self,
        api_url: str | None = None,
        namespace: str | None = None,
        use_mock: bool = True,
        mock_api: MockKubernetesAPI | None = None,
    ):
        self.api_url = api_url or settings.kubernetes_api_url
        self.namespace = namespace or settings.kubernetes_namespace
        self.use_mock = use_mock
        self.mock = mock_api or MockKubernetesAPI()

    def get_replicas(self, service: str) -> int | None:
        """Get current replica count for a service deployment."""
        if self.use_mock:
            return self.mock.get_replica_count(service, self.namespace)
        try:
            url = (
                f"{self.api_url}/apis/apps/v1/namespaces/"
                f"{self.namespace}/deployments/{service}"
            )
            resp = requests.get(url, timeout=5)
            resp.raise_for_status()
            data = resp.json()
            return data.get("spec", {}).get("replicas")
        except Exception as exc:
            logger.error(f"[k8s] Failed to get replicas for {service}: {exc}")
            return None

    def set_replicas(self, service: str, replicas: int) -> bool:
        """Scale a deployment to N replicas."""
        if self.use_mock:
            result = self.mock.patch_deployment_replicas(
                service, replicas, self.namespace
            )
            return result is not None

        try:
            url = (
                f"{self.api_url}/apis/apps/v1/namespaces/"
                f"{self.namespace}/deployments/{service}/scale"
            )
            patch = {"spec": {"replicas": replicas}}
            resp = requests.patch(
                url,
                json=patch,
                headers={"Content-Type": "application/merge-patch+json"},
                timeout=5,
            )
            resp.raise_for_status()
            logger.info(f"[k8s] Scaled {service} to {replicas} replicas")
            return True
        except Exception as exc:
            logger.error(f"[k8s] Failed to scale {service}: {exc}")
            return False

    def get_deployment(self, service: str) -> dict[str, Any] | None:
        """Get full deployment spec."""
        if self.use_mock:
            return self.mock.get_deployment(service, self.namespace)
        try:
            url = (
                f"{self.api_url}/apis/apps/v1/namespaces/"
                f"{self.namespace}/deployments/{service}"
            )
            resp = requests.get(url, timeout=5)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.error(f"[k8s] Failed to get deployment {service}: {exc}")
            return None

    def list_deployments(self) -> list[dict[str, Any]]:
        """List all deployments in the namespace."""
        if self.use_mock:
            return self.mock.list_deployments(self.namespace)
        try:
            url = (
                f"{self.api_url}/apis/apps/v1/namespaces/"
                f"{self.namespace}/deployments"
            )
            resp = requests.get(url, timeout=5)
            resp.raise_for_status()
            return resp.json().get("items", [])
        except Exception as exc:
            logger.error(f"[k8s] Failed to list deployments: {exc}")
            return []

    def register_service(
        self,
        service: str,
        initial_replicas: int = 1,
        image: str = "nginx:latest",
    ) -> None:
        """Register a service with the mock API — for testing only."""
        if self.use_mock:
            self.mock.create_deployment(
                service, self.namespace, initial_replicas, image
            )