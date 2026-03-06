from __future__ import annotations

import logging


def configure_logging(app_env: str) -> None:
    log_level = logging.DEBUG if app_env in {"local", "dev", "test"} else logging.INFO

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        force=True,
    )
