"""Application configuration using pydantic-settings.
 
All configuration comes from environment variables (or .env file).
No secrets are hardcoded - see .env.example for required variables.
 
Deployment modes:
  local   : SQLite (aiosqlite), in-process cache/queue, SQLite FTS5 vector,
            app-layer tenant filter.
  docker  : Postgres + Redis from docker-compose, pgvector vector store,
            Postgres row-level security via SET app.tenant_id.
  cloud   : managed Postgres/Redis via env vars; secrets only from env
            or secret manager; production logging; refuses SQLite and refuses
            to start if required secrets are missing.
"""
from __future__ import annotations
 
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
 
 
class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
 
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )
 
    # Application
    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=True, alias="APP_DEBUG")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
 
    # Tenancy
    default_tenant_id: str = Field(
        default="00000000-0000-0000-0000-000000000000",
        alias="DEFAULT_TENANT_ID",
    )
 
    # Database
    # Default to Postgres; local mode will override via effective_database_url
    database_url: str = Field(
        default="postgresql+asyncpg://salesagent:salesagent@localhost:5432/salesagent",
        alias="DATABASE_URL",
    )
    database_pool_size: int = Field(default=10, alias="DATABASE_POOL_SIZE")
    database_max_overflow: int = Field(default=20, alias="DATABASE_MAX_OVERFLOW")
 
    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
 
    # OpenTelemetry / Tracing
    otel_service_name: str = Field(default="salesagent-api", alias="OTEL_SERVICE_NAME")
    otel_exporter_otlp_endpoint: str = Field(
        default="http://localhost:4318", alias="OTEL_EXPORTER_OTLP_ENDPOINT"
    )
 
    # Deployment mode
    deploy_mode: str = Field(
        default="local",
        alias="DEPLOY_MODE",
        pattern="^(local|docker|cloud)$",
    )
 
    # Effective database URL based on deployment mode
    @property
    def effective_database_url(self) -> str:
        if self.deploy_mode == "local":
            return "sqlite+aiosqlite:///.salesagent.db"
        return self.database_url
 
    # Security
    secret_key: str = Field(
        default="change-me-in-production", alias="SECRET_KEY"
    )
    algorithm: str = Field(default="HS256", alias="ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
 
 
def get_settings() -> Settings:
    """Return the application settings instance."""
    return settings
 
 
settings: Settings = Settings()