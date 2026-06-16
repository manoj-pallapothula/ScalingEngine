"""
Traffic metrics storage.
Saves ServiceMetrics snapshots to PostgreSQL.
Used by the prediction engine for historical pattern learning.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Column, String, Float, Integer,
    DateTime, Index, create_engine
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from scaling.metrics.models import ServiceMetrics
from scaling.utils.logger import get_logger

logger = get_logger(__name__)
Base = declarative_base()


class ServiceMetricsDB(Base):
    __tablename__ = "service_metrics"

    id = Column(String, primary_key=True)
    service = Column(String, nullable=False, index=True)
    timestamp = Column(Float, nullable=False, index=True)
    rps = Column(Float, nullable=False, default=0.0)
    error_rate = Column(Float, nullable=False, default=0.0)
    latency_p99 = Column(Float, nullable=False, default=0.0)
    latency_p95 = Column(Float, nullable=False, default=0.0)
    latency_p50 = Column(Float, nullable=False, default=0.0)
    active_connections = Column(Integer, nullable=False, default=0)
    cpu_usage = Column(Float, nullable=False, default=0.0)
    memory_usage = Column(Float, nullable=False, default=0.0)
    current_replicas = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_service_timestamp', 'service', 'timestamp'),
    )


class MetricsStorage:
    """Saves and retrieves service metrics snapshots."""

    def __init__(self, session: Session):
        self.session = session

    def save(self, metrics: ServiceMetrics) -> None:
        """Save a ServiceMetrics snapshot."""
        db = ServiceMetricsDB(
            id=str(uuid.uuid4()),
            service=metrics.service,
            timestamp=metrics.timestamp,
            rps=metrics.rps,
            error_rate=metrics.error_rate,
            latency_p99=metrics.latency_p99,
            latency_p95=metrics.latency_p95,
            latency_p50=metrics.latency_p50,
            active_connections=metrics.active_connections,
            cpu_usage=metrics.cpu_usage,
            memory_usage=metrics.memory_usage,
            current_replicas=metrics.current_replicas,
        )
        self.session.add(db)
        self.session.commit()

    def get_history(
        self,
        service: str,
        start_time: float,
        end_time: float,
        limit: int = 1000,
    ) -> list[ServiceMetrics]:
        """Get historical metrics for a service in a time range."""
        rows = (
            self.session.query(ServiceMetricsDB)
            .filter(
                ServiceMetricsDB.service == service,
                ServiceMetricsDB.timestamp >= start_time,
                ServiceMetricsDB.timestamp <= end_time,
            )
            .order_by(ServiceMetricsDB.timestamp.asc())
            .limit(limit)
            .all()
        )
        return [self._from_db(r) for r in rows]

    def get_latest(self, service: str) -> ServiceMetrics | None:
        """Get the most recent metrics for a service."""
        row = (
            self.session.query(ServiceMetricsDB)
            .filter(ServiceMetricsDB.service == service)
            .order_by(ServiceMetricsDB.timestamp.desc())
            .first()
        )
        return self._from_db(row) if row else None

    def get_services(self) -> list[str]:
        """List all services that have metrics."""
        rows = self.session.query(ServiceMetricsDB.service).distinct().all()
        return [r[0] for r in rows]

    def delete_older_than(self, cutoff: float) -> int:
        """Delete metrics older than cutoff — retention policy."""
        deleted = (
            self.session.query(ServiceMetricsDB)
            .filter(ServiceMetricsDB.timestamp < cutoff)
            .delete()
        )
        self.session.commit()
        return deleted

    def _from_db(self, row: ServiceMetricsDB) -> ServiceMetrics:
        return ServiceMetrics(
            service=row.service,
            timestamp=row.timestamp,
            rps=row.rps,
            error_rate=row.error_rate,
            latency_p99=row.latency_p99,
            latency_p95=row.latency_p95,
            latency_p50=row.latency_p50,
            active_connections=row.active_connections,
            cpu_usage=row.cpu_usage,
            memory_usage=row.memory_usage,
            current_replicas=row.current_replicas,
        )