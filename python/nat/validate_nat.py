# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 5 (optional) - validate inputs/nat.csv, offline and against the live FMC.

Columns (same as the dCloud starter kit):
  name,nat_type,source_network,translated_network,destination_interface

- nat_type: STATIC or DYNAMIC
- source_network / translated_network: existing host or network object names
- destination_interface: existing security zone or interface group name (e.g. outside)
Row numbers count the header as row 1.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import InputError, read_csv, row_number

log = get_logger(__name__)
COLUMNS = ["name", "nat_type", "source_network", "translated_network", "destination_interface"]
NAT_TYPES = {"STATIC", "DYNAMIC"}


def validate_rows_offline(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows):
        n = row_number(i)
        if not row["name"]:
            errors.append(f"Row {n}: name is empty")
        elif row["name"].lower() in seen:
            errors.append(f"Row {n}: duplicate NAT rule name {row['name']}")
        seen.add(row["name"].lower())
        if row["nat_type"].upper() not in NAT_TYPES:
            errors.append(f"Row {n}: invalid nat_type {row['nat_type']}")
        for col in ("source_network", "translated_network", "destination_interface"):
            if not row[col]:
                errors.append(f"Row {n}: {col} is empty")
    return errors


def build_lookup(client: FMCClient) -> dict[str, dict[str, dict]]:
    def index(*suffixes: str) -> dict[str, dict]:
        table = {}
        for suffix in suffixes:
            for obj in client.get_all_config(suffix, expanded=False):
                table[obj["name"].lower()] = {"id": obj["id"], "name": obj["name"], "type": obj["type"]}
        return table

    return {
        "network": index("object/hosts", "object/networks"),
        "interface": index("object/securityzones", "object/interfacegroups"),
    }


def validate_references(rows: list[dict[str, str]], lookup: dict[str, dict[str, dict]]) -> list[str]:
    errors = []
    for i, row in enumerate(rows):
        n = row_number(i)
        for col in ("source_network", "translated_network"):
            if row[col] and row[col].lower() not in lookup["network"]:
                errors.append(f"Row {n}: unknown network object {row[col]}")
        dest = row["destination_interface"]
        if dest and dest.lower() not in lookup["interface"]:
            errors.append(f"Row {n}: unknown security zone or interface group {dest}")
    return errors


def load_and_validate(client: FMCClient, path: str, policy_id: str) -> tuple[list[dict[str, str]], list[str], dict]:
    rows = read_csv(path, COLUMNS)
    if not rows:
        return rows, ["file has no data rows"], {}
    errors = validate_rows_offline(rows)
    if errors:
        return rows, errors, {}
    if not policy_id:
        return rows, ["NAT_POLICY_ID is not set in python/.env"], {}
    try:
        client.get(client.config_path(f"policy/ftdnatpolicies/{policy_id}"))
    except FMCError as exc:
        if exc.status == 404:
            return rows, [f"NAT policy {policy_id} not found on FMC (check NAT_POLICY_ID)"], {}
        raise
    lookup = build_lookup(client)
    return rows, validate_references(rows, lookup), lookup


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        settings = load_settings()
        path = argv[0] if argv else settings.nat_input
        rows, errors, _ = load_and_validate(FMCClient(settings), path, settings.nat_policy_id)
    except (ConfigError, FMCError, InputError) as exc:
        log.error("Validation FAILED — %s", exc)
        return 1
    if errors:
        for err in errors:
            log.error("Validation FAILED — %s", err)
        return 1
    log.info("Validation PASSED: %d NAT rule(s)", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
