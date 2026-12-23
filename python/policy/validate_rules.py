# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 4 - validate inputs/rules.csv, offline and against the live FMC.

Columns:
  name,action,source_zone,destination_zone,source_network,destination_network,service,log,comment

- action: ALLOW, BLOCK, BLOCK_RESET, TRUST or MONITOR
- zones, networks and service must already exist on FMC (leave empty for "any")
- log: true/false (log at end of connection)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import InputError, find_duplicates, read_csv

log = get_logger(__name__)
COLUMNS = [
    "name", "action", "source_zone", "destination_zone",
    "source_network", "destination_network", "service", "log", "comment",
]
ACTIONS = {"ALLOW", "BLOCK", "BLOCK_RESET", "TRUST", "MONITOR"}
BOOL = {"true", "false", "yes", "no", ""}

# CSV column -> lookup table it must exist in
REFERENCES = {
    "source_zone": "zone",
    "destination_zone": "zone",
    "source_network": "network",
    "destination_network": "network",
    "service": "service",
}


def validate_rows_offline(rows: list[dict[str, str]]) -> list[str]:
    dupes = sorted(find_duplicates(r["name"] for r in rows if r["name"]))
    errors = [f"duplicate rule name in file: {d}" for d in dupes]
    for i, row in enumerate(rows, start=1):
        if not row["name"]:
            errors.append(f"Row {i}: name is empty")
        if row["action"].upper() not in ACTIONS:
            errors.append(f"Row {i}: action must be one of {', '.join(sorted(ACTIONS))}")
        if row["log"].lower() not in BOOL:
            errors.append(f"Row {i}: log must be true or false")
    return errors


def build_lookup(client: FMCClient) -> dict[str, dict[str, dict]]:
    """Name (lower case) -> {id, name, type} for zones, network objects/groups and services."""
    def index(*suffixes: str) -> dict[str, dict]:
        table = {}
        for suffix in suffixes:
            for obj in client.get_all_config(suffix, expanded=False):
                table[obj["name"].lower()] = {"id": obj["id"], "name": obj["name"], "type": obj["type"]}
        return table

    return {
        "zone": index("object/securityzones"),
        "network": index("object/networkaddresses", "object/networkgroups"),
        "service": index("object/protocolportobjects", "object/portobjectgroups"),
    }


def validate_references(rows: list[dict[str, str]], lookup: dict[str, dict[str, dict]]) -> list[str]:
    errors = []
    for i, row in enumerate(rows, start=1):
        for column, table in REFERENCES.items():
            value = row[column]
            if value and value.lower() not in lookup[table]:
                errors.append(f"Row {i}: unknown {table} {value}")
    return errors


def validate_against_fmc(client: FMCClient, rows: list[dict[str, str]], policy_id: str) -> tuple[list[str], dict]:
    if not policy_id:
        return ["ACCESS_POLICY_ID is not set in python/.env (copy the id from access_policies.json)"], {}
    try:
        client.get(client.config_path(f"policy/accesspolicies/{policy_id}"))
    except FMCError as exc:
        if exc.status == 404:
            return [f"access policy {policy_id} not found on FMC (check ACCESS_POLICY_ID)"], {}
        raise
    lookup = build_lookup(client)
    return validate_references(rows, lookup), lookup


def load_and_validate(client: FMCClient, path: str, policy_id: str) -> tuple[list[dict[str, str]], list[str], dict]:
    rows = read_csv(path, COLUMNS)
    if not rows:
        return rows, ["file has no data rows"], {}
    errors = validate_rows_offline(rows)
    if errors:
        return rows, errors, {}
    errors, lookup = validate_against_fmc(client, rows, policy_id)
    return rows, errors, lookup


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        settings = load_settings()
        path = argv[0] if argv else settings.rules_input
        rows, errors, _ = load_and_validate(FMCClient(settings), path, settings.access_policy_id)
    except (ConfigError, FMCError, InputError) as exc:
        log.error("Validation FAILED — %s", exc)
        return 1
    if errors:
        for err in errors:
            log.error("Validation FAILED — %s", err)
        return 1
    log.info("Validation PASSED: %d rule(s); every zone, network and service exists on FMC", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
