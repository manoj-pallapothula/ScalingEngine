"""Central configuration via pydantic-settings."""
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # Database
    database_url: str = Field(
        default="postgresql://scaling_user:scaling_pass@localhost:5432/scaling_db",
        alias="DATABASE_URL",
    )
    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        alias="REDIS_URL",
    )
    # Kubernetes
    kubernetes_api_url: str = Field(
        default="http://localhost:8001",
        alias="KUBERNETES_API_URL",
    )
    kubernetes_namespace: str = Field(
        default="default",
        alias="KUBERNETES_NAMESPACE",
    )
    # Prometheus
    prometheus_url: str = Field(
        default="http://localhost:9090",
        alias="PROMETHEUS_URL",
    )
    # App
    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    scaling_interval_seconds: int = Field(default=30, alias="SCALING_INTERVAL_SECONDS")
    prediction_window_minutes: int = Field(default=5, alias="PREDICTION_WINDOW_MINUTES")
    cooldown_seconds: int = Field(default=120, alias="COOLDOWN_SECONDS")

    model_config = {"env_file": ".env", "populate_by_name": True}


settings = Settings()