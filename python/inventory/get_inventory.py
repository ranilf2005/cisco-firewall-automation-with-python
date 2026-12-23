# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""USE CASE 1 - read-only inventory export.

Writes domains, devices, access policies, host objects, network objects and
security zones as JSON files to outputs/reports/.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "common" importable

from common.config import ConfigError, load_settings
from common.fmc_client import FMCClient, FMCError
from common.logger import get_logger
from common.utils import write_json

log = get_logger(__name__)

EXPORTS = {
    "devices.json": "devices/devicerecords",
    "access_policies.json": "policy/accesspolicies",
    "host_objects.json": "object/hosts",
    "network_objects.json": "object/networks",
    "security_zones.json": "object/securityzones",
}


def export_inventory(client: FMCClient, reports_dir: Path) -> dict[str, int]:
    counts = {}
    domains = client.get_domains()
    write_json(reports_dir / "domains.json", domains)
    counts["domains.json"] = len(domains)
    for filename, suffix in EXPORTS.items():
        items = client.get_all_config(suffix)
        write_json(reports_dir / filename, items)
        counts[filename] = len(items)
    return counts


def main(argv: list[str] | None = None) -> int:
    try:
        settings = load_settings()
        client = FMCClient(settings)
        counts = export_inventory(client, settings.reports_dir)
    except (ConfigError, FMCError) as exc:
        log.error("%s", exc)
        return 1
    for name, n in counts.items():
        log.info("%-22s %d item(s)", name, n)
    log.info("Domain UUID in use: %s", client.domain_uuid)
    log.info("Inventory export complete. Files written to outputs/reports")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
