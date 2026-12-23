# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""Helpers: CSV/JSON files and IP address checks."""

from __future__ import annotations

import csv
import ipaddress
import json
from pathlib import Path
from typing import Any
from collections.abc import Iterable

from common.config import PROJECT_ROOT


class InputError(ValueError):
    """Raised when an input file cannot be used at all."""


def resolve(path: str | Path) -> Path:
    """Resolve a path relative to the project root (so scripts work from any folder)."""
    p = Path(path)
    return p if p.is_absolute() else PROJECT_ROOT / p


def read_csv(path: str | Path, required_columns: Iterable[str]) -> list[dict[str, str]]:
    """Read a CSV file into a list of dicts with stripped values."""
    p = resolve(path)
    if not p.exists():
        raise InputError(f"Input file not found: {p}")
    with p.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        header = [h.strip() for h in (reader.fieldnames or [])]
        missing = [c for c in required_columns if c not in header]
        if missing:
            raise InputError(f"{p.name}: missing column(s): {', '.join(missing)}")
        rows = []
        for raw in reader:
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if any(row.values()):  # ignore blank lines
                rows.append(row)
    return rows


def write_json(path: str | Path, data: Any) -> Path:
    p = resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return p


def write_csv(path: str | Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> Path:
    p = resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return p


def is_ip_address(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def network_error(value: str) -> str | None:
    """Return None if value is a valid network (e.g. 10.1.1.0/24), else a reason."""
    if "/" not in value:
        return "network must be in CIDR form, e.g. 10.10.20.0/24"
    try:
        ipaddress.ip_network(value, strict=True)
    except ValueError as exc:
        return str(exc)
    return None


def split_names(value: str) -> list[str]:
    """Split a CSV cell that may hold several names separated by ';'."""
    return [v.strip() for v in (value or "").split(";") if v.strip()]


def row_number(index: int) -> int:
    """Spreadsheet-style row number for data row `index` (0-based): the header is row 1."""
    return index + 2


def find_duplicates(values: Iterable[str]) -> set[str]:
    seen: set[str] = set()
    dupes: set[str] = set()
    for v in values:
        key = v.lower()
        if key in seen:
            dupes.add(v)
        seen.add(key)
    return dupes
