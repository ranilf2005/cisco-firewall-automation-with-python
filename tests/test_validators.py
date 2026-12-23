# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

from objects.validate_objects import validate_file as validate_objects_file
from objects.validate_objects import validate_rows as validate_objects
from policy.validate_rules import validate_references, validate_rows_offline
from services.validate_services import port_error
from services.validate_services import validate_file as validate_services_file

ROOT = Path(__file__).resolve().parents[1]


def test_shipped_object_and_service_csvs_are_valid():
    assert validate_objects_file(str(ROOT / "inputs/objects.csv"))[1] == []
    assert validate_services_file(str(ROOT / "inputs/services.csv"))[1] == []


def test_object_errors():
    rows = [
        {"name": "A", "type": "Host", "value": "10.0.0.300", "description": ""},
        {"name": "B", "type": "Network", "value": "10.0.0.1/24", "description": ""},
        {"name": "B", "type": "Range", "value": "x", "description": ""},
    ]
    errors = validate_objects(rows)
    assert any("duplicate name" in e for e in errors)
    assert any("Row 1" in e and "host IP" in e for e in errors)
    assert any("Row 2" in e and "host bits" in e for e in errors)
    assert any("Row 3" in e and "Host or Network" in e for e in errors)


def test_port_rules():
    assert port_error("443") is None
    assert port_error("8000-8080") is None
    assert port_error("0") and port_error("70000") and port_error("90-80") and port_error("http")


def test_rule_offline_and_reference_checks():
    row = {"name": "R1", "action": "ALLOW", "source_zone": "inside", "destination_zone": "server",
           "source_network": "APP1_HOST", "destination_network": "", "service": "MYSQL_TCP",
           "log": "true", "comment": ""}
    assert validate_rows_offline([row]) == []
    assert validate_rows_offline([{**row, "action": "PERMIT"}])
    lookup = {"zone": {"inside": {}}, "network": {"app1_host": {}}, "service": {"mysql_tcp": {}}}
    assert validate_references([row], lookup) == ["Row 1: unknown zone server"]
