"""Contract test: /health endpoint.

Tests that the health endpoint returns the expected shape and status.

The HTTP 200 OK status code used as the success indicator.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from salesagent.main import app

HTTP_OK = 200


class TestHealthEndpoint:
    """Test the /health endpoint."""

    def setup_method(self) -> None:
        self.client = TestClient(app)

    def test_health_returns_200(self) -> None:
        response = self.client.get("/health")
        assert response.status_code == HTTP_OK

    def test_health_returns_ok_status(self) -> None:
        response = self.client.get("/health")
        data = response.json()
        assert data["status"] == "ok"

    def test_health_returns_service_name(self) -> None:
        response = self.client.get("/health")
        data = response.json()
        assert "service" in data
        assert data["service"] == "salesagent-api"

    def test_health_returns_environment(self) -> None:
        response = self.client.get("/health")
        data = response.json()
        assert "environment" in data

    def test_health_returns_version(self) -> None:
        response = self.client.get("/health")
        data = response.json()
        assert "version" in data

    def test_health_response_shape(self) -> None:
        response = self.client.get("/health")
        data = response.json()
        required_keys = {"status", "service", "environment", "version"}
        assert required_keys.issubset(set(data.keys()))
