"""Test configuration module - red tests first (TDD).

These tests verify that the Settings class loads correctly from
environment variables and provides sensible defaults.

Default port values.
"""
from __future__ import annotations

DEFAULT_APP_PORT = 8000
ALTERNATE_APP_PORT = 3000

from uuid import UUID

from salesagent.core.config import Settings


class TestSettingsDefaults:
    """Test default settings values."""

    def test_app_env_default(self) -> None:
        settings = Settings()
        assert settings.app_env == "development"

    def test_app_debug_default(self) -> None:
        settings = Settings()
        assert settings.app_debug is True

    def test_app_host_default(self) -> None:
        settings = Settings()
        assert settings.app_host == "0.0.0.0"

    def test_app_port_default(self) -> None:
        settings = Settings()
        assert settings.app_port == DEFAULT_APP_PORT

    def test_default_tenant_id_is_uuid(self) -> None:
        settings = Settings()
        assert isinstance(UUID(settings.default_tenant_id), UUID)

    def test_database_url_default(self) -> None:
        settings = Settings()
        assert settings.database_url.startswith("postgresql+asyncpg://")

    def test_redis_url_default(self) -> None:
        settings = Settings()
        assert settings.redis_url.startswith("redis://")

    def test_otel_service_name_default(self) -> None:
        settings = Settings()
        assert settings.otel_service_name == "salesagent-api"

    def test_secret_key_not_empty(self) -> None:
        settings = Settings()
        assert settings.secret_key != ""