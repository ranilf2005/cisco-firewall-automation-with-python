# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 4 - create access rules in ACCESS_POLICY_ID from a CSV file (idempotent).

Rules are validated against FMC first. Existing rules (same name) are skipped.
Rules are added to the policy but NOT deployed. Use --dry-run to see the plan only.
Writes outputs/reports/rules_result.csv.
"""

from __future__ import annotations

import argparse

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import InputError, split_names, write_csv
from policy.validate_rules import REFERENCES, load_and_validate

log = get_logger(__name__)
RESULT_FIELDS = ["rule_name", "status", "detail"]
PAYLOAD_KEYS = {
    "src_zones": "sourceZones",
    "dst_zones": "destinationZones",
    "src_networks": "sourceNetworks",
    "dst_networks": "destinationNetworks",
    "service_objects": "destinationPorts",
}


def _yes(value: str) -> bool:
    return value.strip().lower() in {"true", "yes", "1", "y"}


def build_payload(row: dict[str, str], lookup: dict[str, dict[str, dict]]) -> dict:
    log_begin, log_end = _yes(row["log_begin"]), _yes(row["log_end"])
    payload: dict = {
        "name": row["rule_name"],
        "type": "AccessRule",
        "action": row["action"].upper(),
        "enabled": _yes(row["enabled"]) if row["enabled"] else True,
        "logBegin": log_begin,
        "logEnd": log_end,
        "sendEventsToFMC": log_begin or log_end,
    }
    for column, key in PAYLOAD_KEYS.items():
        table = REFERENCES[column][0]
        names = split_names(row[column])
        if names:
            payload[key] = {"objects": [lookup[table][n.lower()] for n in names]}
    if row.get("comment"):
        payload["newComments"] = [row["comment"]]
    return payload


def create_rules(client: FMCClient, policy_id: str, rows: list[dict[str, str]], lookup: dict,
                 dry_run: bool = False) -> list[dict[str, str]]:
    path = client.config_path(f"policy/accesspolicies/{policy_id}/accessrules")
    existing = {r.get("name", "").lower() for r in client.get_all(path, expanded=False)}
    results = []
    for row in rows:
        name = row["rule_name"]
        result = {"rule_name": name}
        if name.lower() in existing:
            result.update(status="SKIP", detail="Rule already exists")
        elif dry_run:
            result.update(status="PLAN", detail="Would be created (dry run)")
        else:
            try:
                client.post(path, json=build_payload(row, lookup))
                result.update(status="CREATED", detail="Access rule created")
                existing.add(name.lower())
            except FMCError as exc:
                result.update(status="FAILED", detail=str(exc))
        log.info("%-8s %s", result["status"], name)
        results.append(result)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default=None, help="input CSV (default: RULES_INPUT)")
    parser.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        client = FMCClient(settings)
        rows, errors, lookup = load_and_validate(client, args.csv or settings.rules_input, settings.access_policy_id)
        if errors:
            for err in errors:
                log.error("Validation FAILED — %s", err)
            return 1
        results = create_rules(client, settings.access_policy_id, rows, lookup, dry_run=args.dry_run)
    except (ConfigError, FMCError, InputError) as exc:
        log.error("%s", exc)
        return 1
    out = write_csv(settings.reports_dir / "rules_result.csv", results, RESULT_FIELDS)
    log.info("Rule creation complete: %s", out)
    if any(r["status"] == "CREATED" for r in results):
        log.warning("Changes are NOT live yet. Deploy the policy from FMC to the FTD (Deploy > Deployment).")
    return 1 if any(r["status"] == "FAILED" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
