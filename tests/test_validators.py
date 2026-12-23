# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path

from common.utils import read_csv, split_names
from nat.validate_nat import validate_references as validate_nat_refs
from nat.validate_nat import validate_rows_offline as validate_nat_offline
from objects.validate_objects import validate_file as validate_objects_file
from objects.validate_objects import validate_rows as validate_objects
from policy.validate_rules import COLUMNS as RULE_COLUMNS
from policy.validate_rules import validate_references, validate_rows_offline
from services.validate_services import port_error
from services.validate_services import validate_file as validate_services_file

ROOT = Path(__file__).resolve().parents[1]


def test_shipped_object_and_service_csvs_are_valid():
    assert validate_objects_file(str(ROOT / "inputs/objects.csv"))[1] == []
    assert validate_services_file(str(ROOT / "inputs/services.csv"))[1] == []


def test_object_errors_use_spreadsheet_row_numbers():
    rows = [
        {"name": "A", "type": "Host", "value": "10.0.0.300", "description": ""},
        {"name": "B", "type": "Host", "value": "10.0.0.0/24", "description": ""},
        {"name": "B", "type": "Range", "value": "x", "description": ""},
        {"name": "C", "type": "Network", "value": "10.0.0.1/24", "description": ""},
    ]
    errors = validate_objects(rows)
    assert "Row 2: invalid IP or subnet value 10.0.0.300" in errors
    assert "Row 3: Host type cannot use subnet value 10.0.0.0/24" in errors
    assert "Row 4: duplicate object name in CSV: B" in errors
    assert any(e.startswith("Row 4: invalid type Range") for e in errors)
    assert any(e.startswith("Row 5: Network type should use a valid CIDR") for e in errors)


def test_port_rules():
    assert port_error("443") is None
    assert port_error("8000-8080") is None
    assert port_error("0") and port_error("70000") and port_error("90-80") and port_error("http")


def test_split_names():
    assert split_names(" inside ; outside;") == ["inside", "outside"]
    assert split_names("") == []


LOOKUP = {
    "zone": {"inside": {}, "outside": {}},
    "network": {"app1_host": {}, "db1_host": {}, "app1_net": {}, "dns1": {}},
    "service": {"mysql_tcp": {}, "dns_udp": {}},
}


def test_shipped_rules_csv_has_the_lab_teaching_error():
    """The dCloud lab asks students to find and fix zone 'server' on row 2."""
    rows = read_csv(ROOT / "inputs/rules.csv", RULE_COLUMNS)
    assert validate_rows_offline(rows) == []
    assert validate_references(rows, LOOKUP) == ["Row 2: unknown zone server"]
    fixed = [{**r, "dst_zones": r["dst_zones"].replace("server", "inside")} for r in rows]
    assert validate_references(fixed, LOOKUP) == []


def test_rule_offline_checks():
    row = {c: "" for c in RULE_COLUMNS}
    row.update(rule_name="R1", action="PERMIT", enabled="maybe", log_begin="false", log_end="true")
    errors = validate_rows_offline([row])
    assert "Row 2: invalid action PERMIT" in errors and "Row 2: enabled must be true or false" in errors


def test_nat_checks():
    rows = read_csv(ROOT / "inputs/nat.csv", ["name", "nat_type", "source_network",
                                             "translated_network", "destination_interface"])
    assert validate_nat_offline(rows) == []
    lookup = {"network": LOOKUP["network"], "interface": {"outside": {}}}
    assert validate_nat_refs(rows, lookup) == []
    bad = [{**rows[0], "nat_type": "PAT", "destination_interface": "dmz"}]
    assert validate_nat_offline(bad) == ["Row 2: invalid nat_type PAT"]
    assert validate_nat_refs(bad, lookup) == ["Row 2: unknown security zone or interface group dmz"]
