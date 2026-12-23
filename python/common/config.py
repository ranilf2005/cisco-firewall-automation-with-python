# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""Load FMC connection settings from python/.env and the environment.

Environment variables that are already set take precedence over python/.env,
so CI/CD pipelines can inject secrets without writing a file.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / "python" / ".env"
REPORTS_DIR = PROJECT_ROOT / "outputs" / "reports"


# Starter naming policy: object names start with an approved prefix.
DEFAULT_NAMING_PATTERN = r"^(APP|NET_|HOST_|DB|DNS)"


class ConfigError(ValueError):
    """Raised when required settings are missing or unsafe."""


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    fmc_host: str
    fmc_username: str
    fmc_password: str = field(repr=False)
    domain_uuid: str = ""
    verify_ssl: bool = True
    access_policy_id: str = ""
    nat_policy_id: str = ""
    objects_input: str = "inputs/objects.csv"
    services_input: str = "inputs/services.csv"
    rules_input: str = "inputs/rules.csv"
    nat_input: str = "inputs/nat.csv"
    naming_pattern: str = DEFAULT_NAMING_PATTERN
    reports_dir: Path = REPORTS_DIR


def load_settings(env_file: Path | None = ENV_FILE) -> Settings:
    """Read settings; raise ConfigError with a clear message if something is wrong."""
    if env_file is not None and Path(env_file).exists():
        load_dotenv(env_file, override=False)

    host = os.getenv("FMC_HOST", "").strip().rstrip("/")
    user = os.getenv("FMC_USERNAME", "").strip()
    password = os.getenv("FMC_PASSWORD", "")

    missing = [n for n, v in (("FMC_HOST", host), ("FMC_USERNAME", user), ("FMC_PASSWORD", password)) if not v]
    if missing:
        raise ConfigError(
            f"Missing settings: {', '.join(missing)}. Copy python/.env.example to python/.env and fill it in."
        )
    placeholders = [
        n for n, v in (("FMC_HOST", host), ("FMC_USERNAME", user), ("FMC_PASSWORD", password))
        if "<" in v and ">" in v
    ]
    if placeholders:
        raise ConfigError(
            f"Replace the <...> placeholder(s) in python/.env with your own values: {', '.join(placeholders)}."
        )
    if not host.startswith("https://"):
        raise ConfigError("FMC_HOST must start with https:// (for example https://<your-fmc-address>).")

    return Settings(
        fmc_host=host,
        fmc_username=user,
        fmc_password=password,
        domain_uuid=os.getenv("FMC_DOMAIN_UUID", "").strip(),
        verify_ssl=_as_bool(os.getenv("VERIFY_SSL"), default=True),
        access_policy_id=os.getenv("ACCESS_POLICY_ID", "").strip(),
        nat_policy_id=os.getenv("NAT_POLICY_ID", "").strip(),
        objects_input=os.getenv("OBJECTS_INPUT", "inputs/objects.csv"),
        services_input=os.getenv("SERVICES_INPUT", "inputs/services.csv"),
        rules_input=os.getenv("RULES_INPUT", "inputs/rules.csv"),
        nat_input=os.getenv("NAT_INPUT", "inputs/nat.csv"),
        naming_pattern=os.getenv("NAMING_PATTERN", DEFAULT_NAMING_PATTERN) or DEFAULT_NAMING_PATTERN,
    )
