# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 4 - validate inputs/rules.csv, offline and against the live FMC.

Columns (same as the dCloud starter kit):
  rule_name,src_zones,dst_zones,src_networks,dst_networks,service_objects,
  action,enabled,log_begin,log_end,comment

- zones / networks / service_objects: one or more names separated by ';'
  (leave empty for "any"); every name must already exist on FMC
- action: ALLOW, BLOCK, BLOCK_RESET, TRUST or MONITOR
- enabled, log_begin, log_end: true/false
Row numbers count the header as row 1, like a spreadsheet.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import InputError, read_csv, row_number, split_names

log = get_logger(__name__)
COLUMNS = [
    "rule_name", "src_zones", "dst_zones", "src_networks", "dst_networks",
    "service_objects", "action", "enabled", "log_begin", "log_end", "comment",
]
ACTIONS = {"ALLOW", "BLOCK", "BLOCK_RESET", "TRUST", "MONITOR"}
BOOL = {"true", "false", "yes", "no", "1", "0", "y", "n", ""}

# CSV column -> (lookup table, word used in error messages)
REFERENCES = {
    "src_zones": ("zone", "zone"),
    "dst_zones": ("zone", "zone"),
    "src_networks": ("network", "network object"),
    "dst_networks": ("network", "network object"),
    "service_objects": ("service", "service object"),
}


def validate_rows_offline(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows):
        n = row_number(i)
        name = row["rule_name"]
        if not name:
            errors.append(f"Row {n}: rule_name is empty")
        elif name.lower() in seen:
            errors.append(f"Row {n}: duplicate rule name {name}")
        seen.add(name.lower())
        if row["action"].upper() not in ACTIONS:
            errors.append(f"Row {n}: invalid action {row['action']}")
        for col in ("enabled", "log_begin", "log_end"):
            if row[col].lower() not in BOOL:
                errors.append(f"Row {n}: {col} must be true or false")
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
    for i, row in enumerate(rows):
        for column, (table, word) in REFERENCES.items():
            for name in split_names(row[column]):
                if name.lower() not in lookup[table]:
                    errors.append(f"Row {row_number(i)}: unknown {word} {name}")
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
