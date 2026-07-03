"""Logging setup using the Python standard library `logging` module.

Per the migration requirement there is no bespoke logger: use `log.info(...)`,
`log.error(...)`, etc. Import the shared logger with:

    from app.logging import log
"""

import logging
import sys

from app.config import settings

_configured = False


def configure_logging() -> None:
    global _configured
    if _configured:
        return
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s %(levelname)s [%(name)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    _configured = True


configure_logging()

# Shared application logger. Use `log.info(...)`, `log.error(...)`, etc.
log = logging.getLogger("salesai")
