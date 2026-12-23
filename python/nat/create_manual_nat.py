# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 5 (optional) - create manual NAT rules in NAT_POLICY_ID from a CSV file.

FMC manual NAT rules have no name, so the CSV name is stored in the rule
description and used to skip rules that already exist. Rules are NOT deployed.
Manual NAT payloads can differ between FMC releases: confirm them in API
Explorer and run with --dry-run first. Writes outputs/reports/nat_result.csv.
"""

from __future__ import annotations

import argparse

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import InputError, write_csv
from nat.validate_nat import load_and_validate

log = get_logger(__name__)
RESULT_FIELDS = ["name", "nat_type", "status", "detail"]


def build_payload(row: dict[str, str], lookup: dict[str, dict[str, dict]]) -> dict:
    return {
        "type": "FTDManualNatRule",
        "natType": row["nat_type"].upper(),
        "enabled": True,
        "description": row["name"],
        "destinationInterface": lookup["interface"][row["destination_interface"].lower()],
        "originalSource": lookup["network"][row["source_network"].lower()],
        "translatedSource": lookup["network"][row["translated_network"].lower()],
    }


def create_nat_rules(client: FMCClient, policy_id: str, rows: list[dict[str, str]], lookup: dict,
                     dry_run: bool = False) -> list[dict[str, str]]:
    path = client.config_path(f"policy/ftdnatpolicies/{policy_id}/manualnatrules")
    existing = {(r.get("description") or "").lower() for r in client.get_all(path, expanded=True)}
    results = []
    for row in rows:
        result = {"name": row["name"], "nat_type": row["nat_type"].upper()}
        if row["name"].lower() in existing:
            result.update(status="SKIP", detail="NAT rule with this description already exists")
        elif dry_run:
            result.update(status="PLAN", detail="Would be created (dry run)")
        else:
            try:
                client.post(path, json=build_payload(row, lookup))
                result.update(status="CREATED", detail=f"{result['nat_type']} NAT rule created")
                existing.add(row["name"].lower())
            except FMCError as exc:
                result.update(status="FAILED", detail=str(exc))
        log.info("%-8s %s", result["status"], row["name"])
        results.append(result)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default=None, help="input CSV (default: NAT_INPUT)")
    parser.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        client = FMCClient(settings)
        rows, errors, lookup = load_and_validate(client, args.csv or settings.nat_input, settings.nat_policy_id)
        if errors:
            for err in errors:
                log.error("Validation FAILED — %s", err)
            return 1
        results = create_nat_rules(client, settings.nat_policy_id, rows, lookup, dry_run=args.dry_run)
    except (ConfigError, FMCError, InputError) as exc:
        log.error("%s", exc)
        return 1
    out = write_csv(settings.reports_dir / "nat_result.csv", results, RESULT_FIELDS)
    log.info("NAT creation complete: %s", out)
    if any(r["status"] == "CREATED" for r in results):
        log.warning("Changes are NOT live yet. Deploy the policy from FMC to the FTD.")
    return 1 if any(r["status"] == "FAILED" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
