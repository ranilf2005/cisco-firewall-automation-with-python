# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
from conftest import FakeClient
from objects.create_objects import create_objects
from policy.create_rules import build_payload, create_rules
from reports.compliance_report import check_objects, check_rules
from services.create_services import create_services

OBJ_ROWS = [
    {"name": "APP1_HOST", "type": "Host", "value": "10.10.10.10", "description": "d"},
    {"name": "APP1_NET", "type": "Network", "value": "10.10.20.0/24", "description": "d"},
]


def test_objects_skip_existing_and_create_missing():
    client = FakeClient({"object/networkaddresses": [{"name": "app1_host"}]})
    results = create_objects(client, OBJ_ROWS)
    assert [r["status"] for r in results] == ["SKIP", "CREATED"]
    path, body = client.posts[0]
    assert path.endswith("/object/networks") and body["type"] == "Network"


def test_dry_run_changes_nothing():
    client = FakeClient()
    assert [r["status"] for r in create_objects(client, OBJ_ROWS, dry_run=True)] == ["PLAN", "PLAN"]
    assert client.posts == []


def test_services_payload():
    client = FakeClient()
    create_services(client, [{"name": "DNS_UDP", "protocol": "udp", "port": "53", "description": ""}])
    assert client.posts[0][1] == {"name": "DNS_UDP", "type": "ProtocolPortObject", "protocol": "UDP",
                                  "port": "53", "description": ""}


LOOKUP = {
    "zone": {"inside": {"id": "z1", "name": "inside", "type": "SecurityZone"}},
    "network": {"app1_host": {"id": "n1", "name": "APP1_HOST", "type": "Host"}},
    "service": {"mysql_tcp": {"id": "p1", "name": "MYSQL_TCP", "type": "ProtocolPortObject"}},
}
RULE = {"name": "ALLOW_APP1_DB", "action": "allow", "source_zone": "inside", "destination_zone": "",
        "source_network": "APP1_HOST", "destination_network": "", "service": "MYSQL_TCP",
        "log": "true", "comment": "why"}


def test_rule_payload_and_idempotency():
    body = build_payload(RULE, LOOKUP)
    assert body["action"] == "ALLOW" and body["logEnd"] is True and body["newComments"] == ["why"]
    assert body["sourceZones"]["objects"][0]["id"] == "z1" and "destinationZones" not in body
    client = FakeClient({"policy/accesspolicies/pol-1/accessrules": [{"name": "ALLOW_APP1_DB"}]})
    assert create_rules(client, "pol-1", [RULE], LOOKUP)[0]["status"] == "SKIP"


def test_compliance_checks():
    objs = [
        {"name": "APP1_HOST", "value": "10.10.10.10"},
        {"name": "gatway_198.18.1.1", "value": "10.10.10.10"},
        {"name": "any-ipv4", "value": "0.0.0.0/0", "metadata": {"readOnly": {"state": True}}},
    ]
    found = {(f["finding_type"], f["name"]) for f in check_objects(objs, r"^[A-Z0-9][A-Z0-9_\-]*$")}
    assert ("NAMING", "gatway_198.18.1.1") in found and ("DUPLICATE_VALUE", "gatway_198.18.1.1") in found
    assert not any(n == "any-ipv4" for _, n in found)
    assert any(n == "any-ipv4" for _, n in
               {(f["finding_type"], f["name"]) for f in check_objects(objs, r"^[A-Z]", include_system=True)})
    rule_found = {f["finding_type"] for f in check_rules([{"name": "R", "logEnd": False}])}
    assert rule_found == {"RULE_LOGGING", "RULE_COMMENT"}
