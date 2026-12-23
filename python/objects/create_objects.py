# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 2 - create host/network objects from a CSV file (idempotent).

Existing objects (same name) are skipped. Use --dry-run to see the plan only.
Writes outputs/reports/objects_result.csv.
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
from objects.validate_objects import validate_file

log = get_logger(__name__)
RESULT_FIELDS = ["name", "type", "value", "status", "detail"]
ENDPOINT = {"host": "object/hosts", "network": "object/networks"}


def create_objects(client: FMCClient, rows: list[dict[str, str]], dry_run: bool = False) -> list[dict[str, str]]:
    existing = {o.get("name", "").lower() for o in client.get_all_config("object/networkaddresses", expanded=False)}
    results = []
    for row in rows:
        kind = row["type"].lower()
        result = {"name": row["name"], "type": row["type"].capitalize(), "value": row["value"]}
        if row["name"].lower() in existing:
            result.update(status="SKIP", detail="Object already exists by name")
        elif dry_run:
            result.update(status="PLAN", detail="Would be created (dry run)")
        else:
            payload = {
                "name": row["name"],
                "type": kind.capitalize(),
                "value": row["value"],
                "description": row.get("description", ""),
            }
            try:
                created = client.post(client.config_path(ENDPOINT[kind]), json=payload)
                result.update(status="CREATED", detail=f"Object created (id {created.get('id', 'n/a')})")
                existing.add(row["name"].lower())
            except FMCError as exc:
                result.update(status="FAILED", detail=str(exc))
        log.info("%-8s %s", result["status"], row["name"])
        results.append(result)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default=None, help="input CSV (default: OBJECTS_INPUT)")
    parser.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        path = args.csv or settings.objects_input
        rows, errors = validate_file(path)
        if errors:
            for err in errors:
                log.error("Validation FAILED — %s", err)
            return 1
        results = create_objects(FMCClient(settings), rows, dry_run=args.dry_run)
    except (ConfigError, FMCError, InputError) as exc:
        log.error("%s", exc)
        return 1
    out = write_csv(settings.reports_dir / "objects_result.csv", results, RESULT_FIELDS)
    log.info("Object creation complete: %s", out)
    return 1 if any(r["status"] == "FAILED" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
