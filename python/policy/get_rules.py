# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 4 helper - list the rules in ACCESS_POLICY_ID (read-only).

Prints one line per rule and writes outputs/reports/access_rules.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import write_json

log = get_logger(__name__)


def main(argv: list[str] | None = None) -> int:
    try:
        settings = load_settings()
        if not settings.access_policy_id:
            raise ConfigError("ACCESS_POLICY_ID is not set in python/.env")
        client = FMCClient(settings)
        rules = client.get_all_config(f"policy/accesspolicies/{settings.access_policy_id}/accessrules")
    except (ConfigError, FMCError) as exc:
        log.error("%s", exc)
        return 1
    for rule in rules:
        print(f"{rule.get('name', ''):<30} {rule.get('action', ''):<12} enabled={rule.get('enabled')}")
    out = write_json(settings.reports_dir / "access_rules.json", rules)
    log.info("%d rule(s) written to %s", len(rules), out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
