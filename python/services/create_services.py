# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 3 - create protocol-port objects from a CSV file (idempotent).

Writes outputs/reports/services_result.csv. Use --dry-run to see the plan only.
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
from services.validate_services import validate_file

log = get_logger(__name__)
RESULT_FIELDS = ["name", "protocol", "port", "status", "detail"]
ENDPOINT = "object/protocolportobjects"


def create_services(client: FMCClient, rows: list[dict[str, str]], dry_run: bool = False) -> list[dict[str, str]]:
    existing = {o.get("name", "").lower() for o in client.get_all_config(ENDPOINT, expanded=False)}
    results = []
    for row in rows:
        proto = row["protocol"].upper()
        result = {"name": row["name"], "protocol": proto, "port": row["port"]}
        if row["name"].lower() in existing:
            result.update(status="SKIP", detail="Service already exists by name")
        elif dry_run:
            result.update(status="PLAN", detail="Would be created (dry run)")
        else:
            payload = {
                "name": row["name"],
                "type": "ProtocolPortObject",
                "protocol": proto,
                "port": row["port"],
                "description": row.get("description", ""),
            }
            try:
                created = client.post(client.config_path(ENDPOINT), json=payload)
                result.update(status="CREATED", detail=f"Service created (id {created.get('id', 'n/a')})")
                existing.add(row["name"].lower())
            except FMCError as exc:
                result.update(status="FAILED", detail=str(exc))
        log.info("%-8s %s %s/%s", result["status"], row["name"], proto, row["port"])
        results.append(result)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default=None, help="input CSV (default: SERVICES_INPUT)")
    parser.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        rows, errors = validate_file(args.csv or settings.services_input)
        if errors:
            for err in errors:
                log.error("Validation FAILED — %s", err)
            return 1
        results = create_services(FMCClient(settings), rows, dry_run=args.dry_run)
    except (ConfigError, FMCError, InputError) as exc:
        log.error("%s", exc)
        return 1
    out = write_csv(settings.reports_dir / "services_result.csv", results, RESULT_FIELDS)
    log.info("Service creation complete: %s", out)
    return 1 if any(r["status"] == "FAILED" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
