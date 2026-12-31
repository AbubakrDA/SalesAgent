"""Test configuration module - red tests first (TDD).

These tests verify that the Settings class loads correctly from
environment variables and provides sensible defaults.
"""

from __future__ import annotations

from uuid import UUID

import pytest

from salesagent.core.config import Settings

DEFAULT_APP_PORT = 8000
ALTERNATE_APP_PORT = 3000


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


class TestSettingsFromEnvironment:
    """Test settings loaded from environment variables."""

    def test_app_env_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("APP_ENV", "production")
        settings = Settings()
        assert settings.app_env == "production"

    def test_app_debug_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("APP_DEBUG", "false")
        settings = Settings()
        assert settings.app_debug is False

    def test_app_port_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("APP_PORT", str(ALTERNATE_APP_PORT))
        settings = Settings()
        assert settings.app_port == ALTERNATE_APP_PORT

    def test_database_url_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://custom:pass@db:5432/custom")
        settings = Settings()
        assert settings.database_url == "postgresql+asyncpg://custom:pass@db:5432/custom"
