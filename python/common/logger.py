# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""Consistent log format for every script: console + outputs/logs/automation.log."""

from __future__ import annotations

import logging
import os

from common.config import PROJECT_ROOT

_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
LOG_FILE = PROJECT_ROOT / "outputs" / "logs" / "automation.log"


def _configure_root() -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    root.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    formatter = logging.Formatter(_FORMAT)
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)
    if os.getenv("LOG_TO_FILE", "true").lower() != "false":
        try:
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
            file_handler.setFormatter(formatter)
            root.addHandler(file_handler)
        except OSError:
            root.warning("Could not open %s; logging to console only", LOG_FILE)


def get_logger(name: str) -> logging.Logger:
    _configure_root()
    return logging.getLogger(name)
