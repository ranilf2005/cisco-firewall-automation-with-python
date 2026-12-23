# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 3 - validate inputs/services.csv offline.

Columns: name,protocol,port,description   (protocol = TCP or UDP; port = 443 or 8000-8080)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.logger import get_logger
from common.utils import InputError, read_csv, row_number

log = get_logger(__name__)
COLUMNS = ["name", "protocol", "port", "description"]


def port_error(port: str) -> str | None:
    parts = port.split("-")
    if len(parts) > 2 or not all(p.isdigit() for p in parts):
        return "port must be a number (443) or a range (8000-8080)"
    nums = [int(p) for p in parts]
    if not all(1 <= n <= 65535 for n in nums):
        return "port must be between 1 and 65535"
    if len(nums) == 2 and nums[0] > nums[1]:
        return "range start must not be greater than range end"
    return None


def validate_rows(rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows):
        n = row_number(i)
        name = row["name"]
        if not name or " " in name:
            errors.append(f"Row {n}: name must be set and contain no spaces")
        elif name.lower() in seen:
            errors.append(f"Row {n}: duplicate service name {name}")
        seen.add(name.lower())
        if row["protocol"].upper() not in {"TCP", "UDP"}:
            errors.append(f"Row {n}: invalid protocol {row['protocol']}")
        reason = port_error(row["port"])
        if reason:
            errors.append(f"Row {n}: invalid port {row['port']} ({reason})")
    return errors


def validate_file(path: str) -> tuple[list[dict[str, str]], list[str]]:
    rows = read_csv(path, COLUMNS)
    if not rows:
        return rows, ["file has no data rows"]
    return rows, validate_rows(rows)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    path = argv[0] if argv else "inputs/services.csv"
    try:
        rows, errors = validate_file(path)
    except InputError as exc:
        log.error("Validation FAILED — %s", exc)
        return 1
    if errors:
        for err in errors:
            log.error("Validation FAILED — %s", err)
        return 1
    log.info("Validation PASSED: %d service(s) in %s", len(rows), path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
