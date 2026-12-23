# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 6 - read-only compliance and audit report.

Checks:
  NAMING           object name does not match NAMING_PATTERN
                   (default: the starter policy, names start with APP, NET_, HOST_, DB or DNS)
  DUPLICATE_VALUE  two network objects have the same value
  RULE_LOGGING     access rule does not log at end of connection (logEnd)
  RULE_COMMENT     access rule has no comment

System-defined (read-only) objects such as any-ipv4 are skipped unless
--include-system is given. Writes outputs/reports/compliance_report.csv.
"""

from __future__ import annotations

import argparse
import re

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import write_csv

log = get_logger(__name__)
FIELDS = ["type", "name", "detail"]


def is_system_object(obj: dict) -> bool:
    read_only = (obj.get("metadata") or {}).get("readOnly") or {}
    return bool(read_only.get("state"))


def check_objects(objects: list[dict], pattern: str, include_system: bool = False) -> list[dict]:
    findings = []
    name_re = re.compile(pattern)
    candidates = [o for o in objects if include_system or not is_system_object(o)]
    first_by_value: dict[str, str] = {}
    for obj in sorted(candidates, key=lambda o: o.get("name", "")):
        name, value = obj.get("name", ""), (obj.get("value") or "").lower()
        if not name_re.match(name):
            detail = f"Object name does not match naming policy {pattern}"
            findings.append({"type": "NAMING", "name": name, "detail": detail})
        if value:
            if value in first_by_value:
                findings.append({
                    "type": "DUPLICATE_VALUE",
                    "name": name,
                    "detail": f"same value {value} as {first_by_value[value]}",
                })
            else:
                first_by_value[value] = name
    return findings


def check_rules(rules: list[dict]) -> list[dict]:
    findings = []
    for rule in rules:
        name = rule.get("name", "")
        if not rule.get("logEnd"):
            findings.append({"type": "RULE_LOGGING", "name": name, "detail": "Rule does not have logEnd enabled"})
        if not (rule.get("commentHistoryList") or rule.get("newComments")):
            findings.append({"type": "RULE_COMMENT", "name": name, "detail": "Rule has no comment"})
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-system", action="store_true", help="also check system-defined objects")
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        if not settings.access_policy_id:
            raise ConfigError("ACCESS_POLICY_ID is not set in python/.env")
        client = FMCClient(settings)
        objects = client.get_all_config("object/hosts") + client.get_all_config("object/networks")
        rules = client.get_all_config(f"policy/accesspolicies/{settings.access_policy_id}/accessrules")
    except (ConfigError, FMCError) as exc:
        log.error("%s", exc)
        return 1
    findings = check_objects(objects, settings.naming_pattern, args.include_system) + check_rules(rules)
    out = write_csv(settings.reports_dir / "compliance_report.csv", findings, FIELDS)
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["type"]] = counts.get(f["type"], 0) + 1
    log.info("Findings: %s", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none")
    log.info("Compliance report written to %s", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
