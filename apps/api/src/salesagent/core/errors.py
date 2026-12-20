"""Application errors and exceptions."""

from __future__ import annotations


class SalesAgentError(Exception):
    """Base exception for SalesAgent application errors."""

    def __init__(self, message: str, code: str = "salesagent_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class TenantIsolationError(SalesAgentError):
    """Raised when tenant isolation is violated."""

    def __init__(self, message: str = "Tenant isolation violation") -> None:
        super().__init__(message, code="tenant_isolation_error")


class ConfigurationError(SalesAgentError):
    """Raised when application configuration is invalid."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="configuration_error")
