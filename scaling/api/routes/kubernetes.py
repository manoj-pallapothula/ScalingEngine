"""
Kubernetes API routes.
GET  /api/v1/kubernetes/deployments     — list all deployments
GET  /api/v1/kubernetes/replicas/{svc}  — get replica count
POST /api/v1/kubernetes/register        — register a service
POST /api/v1/kubernetes/scale           — manually scale a service
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from scaling.kubernetes.client import KubernetesClient
from scaling.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()

# Global Kubernetes client — mock by default
_k8s = KubernetesClient(use_mock=True)


class RegisterRequest(BaseModel):
    service: str
    initial_replicas: int = 1
    image: str = "nginx:latest"


class ScaleRequest(BaseModel):
    service: str
    replicas: int


@router.post("/kubernetes/register")
def register_service(request: RegisterRequest):
    """Register a service with the mock Kubernetes API."""
    _k8s.register_service(
        request.service,
        initial_replicas=request.initial_replicas,
        image=request.image,
    )
    return {
        "status": "ok",
        "service": request.service,
        "initial_replicas": request.initial_replicas,
    }


@router.get("/kubernetes/deployments")
def list_deployments():
    """List all deployments."""
    deployments = _k8s.list_deployments()
    return {
        "deployments": deployments,
        "count": len(deployments),
    }


@router.get("/kubernetes/replicas/{service}")
def get_replicas(service: str):
    """Get current replica count for a service."""
    replicas = _k8s.get_replicas(service)
    if replicas is None:
        raise HTTPException(
            status_code=404,
            detail=f"Service {service} not found"
        )
    return {"service": service, "replicas": replicas}


@router.post("/kubernetes/scale")
def scale_service(request: ScaleRequest):
    """Manually scale a service to N replicas."""
    if request.replicas < 0:
        raise HTTPException(
            status_code=400,
            detail="Replicas must be >= 0"
        )
    success = _k8s.set_replicas(request.service, request.replicas)
    if not success:
        raise HTTPException(
            status_code=404,
            detail=f"Service {request.service} not found"
        )
    return {
        "status": "ok",
        "service": request.service,
        "replicas": request.replicas,
    }


@router.get("/kubernetes/deployment/{service}")
def get_deployment(service: str):
    """Get full deployment spec for a service."""
    deployment = _k8s.get_deployment(service)
    if not deployment:
        raise HTTPException(
            status_code=404,
            detail=f"Deployment {service} not found"
        )
    return deployment