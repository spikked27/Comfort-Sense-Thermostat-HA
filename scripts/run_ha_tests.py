"""Run real HA tests across the supported and current HA releases.

Toolkit 0.13.375 imports an obsolete logger-test helper on HA 2026.11. Our
tests do not use it. Keep that import available, but fail if it is ever called
so the adapter cannot hide a logger-test failure. Import HA first to initialize
its HTTP compatibility aliases before pytest loads HTTP mocking plugins.
"""
import importlib.metadata
import sys

import homeassistant  # noqa: F401
from homeassistant.components import logger


if not hasattr(logger, "_clear_logger_overwrites"):
    def unsupported_logger_fixture(*args, **kwargs):
        raise AssertionError("The test toolkit's obsolete logger helper needs updating")

    logger._clear_logger_overwrites = unsupported_logger_fixture


import pytest  # noqa: E402

if __name__ == "__main__":
    print("Testing HA", importlib.metadata.version("homeassistant"), flush=True)
    raise SystemExit(pytest.main(sys.argv[1:] or ["ha_tests", "-v"]))
