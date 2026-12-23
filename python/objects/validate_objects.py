# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 2 - validate inputs/objects.csv offline (no FMC connection).

Columns: name,type,value,description   (type = Host or Network)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.logger import get_logger
from common.utils import InputError, is_ip_address, network_error, read_csv, row_number

log = get_logger(__name__)
COLUMNS = ["name", "type", "value", "description"]
MAX_NAME = 64


def validate_rows(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows):
        n = row_number(i)
        name, kind, value = row["name"], row["type"].lower(), row["value"]
        if not name:
            errors.append(f"Row {n}: name is empty")
        elif len(name) > MAX_NAME or " " in name:
            errors.append(f"Row {n}: name '{name}' must be 1-{MAX_NAME} characters without spaces")
        elif name.lower() in seen:
            errors.append(f"Row {n}: duplicate object name in CSV: {name}")
        seen.add(name.lower())
        if kind == "host":
            if "/" in value:
                errors.append(f"Row {n}: Host type cannot use subnet value {value}")
            elif not is_ip_address(value):
                errors.append(f"Row {n}: invalid IP or subnet value {value}")
        elif kind == "network":
            reason = network_error(value)
            if reason:
                errors.append(f"Row {n}: Network type should use a valid CIDR subnet, got {value} ({reason})")
        else:
            errors.append(f"Row {n}: invalid type {row['type']}; use Host or Network")
    return errors


def validate_file(path: str) -> tuple[list[dict[str, str]], list[str]]:
    rows = read_csv(path, COLUMNS)
    if not rows:
        return rows, ["file has no data rows"]
    return rows, validate_rows(rows)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    path = argv[0] if argv else "inputs/objects.csv"
    try:
        rows, errors = validate_file(path)
    except InputError as exc:
        log.error("Validation FAILED — %s", exc)
        return 1
    if errors:
        for err in errors:
            log.error("Validation FAILED — %s", err)
        return 1
    log.info("Validation PASSED: %d object(s) in %s", len(rows), path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
