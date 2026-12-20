"""Test logging module - red tests first (TDD)."""

from __future__ import annotations

import logging

from salesagent.core.logging import configure_logging, get_logger


class TestConfigureLogging:
    """Test logging configuration."""

    def test_configure_logging_sets_root_level(self) -> None:
        configure_logging(level=logging.DEBUG)
        root = logging.getLogger()
        assert root.level == logging.DEBUG

    def test_configure_logging_sets_root_level_info(self) -> None:
        configure_logging(level=logging.INFO)
        root = logging.getLogger()
        assert root.level == logging.INFO

    def test_get_logger_returns_logger(self) -> None:
        logger = get_logger("test.module")
        assert isinstance(logger, logging.Logger)
        assert logger.name == "test.module"

    def test_get_logger_same_name_returns_same_instance(self) -> None:
        logger1 = get_logger("salesagent.test")
        logger2 = get_logger("salesagent.test")
        assert logger1 is logger2
