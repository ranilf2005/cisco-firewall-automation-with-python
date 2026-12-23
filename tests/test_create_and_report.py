# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
from conftest import FakeClient
from nat.create_manual_nat import build_payload as build_nat_payload
from nat.create_manual_nat import create_nat_rules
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
RULE = {"rule_name": "ALLOW_APP1_DB", "src_zones": "inside", "dst_zones": "", "src_networks": "APP1_HOST",
        "dst_networks": "", "service_objects": "MYSQL_TCP", "action": "allow", "enabled": "true",
        "log_begin": "false", "log_end": "true", "comment": "why"}


def test_rule_payload_and_idempotency():
    body = build_payload(RULE, LOOKUP)
    assert body["action"] == "ALLOW" and body["logEnd"] is True and body["logBegin"] is False
    assert body["newComments"] == ["why"] and body["sendEventsToFMC"] is True
    assert body["sourceZones"]["objects"][0]["id"] == "z1" and "destinationZones" not in body
    client = FakeClient({"policy/accesspolicies/pol-1/accessrules": [{"name": "ALLOW_APP1_DB"}]})
    assert create_rules(client, "pol-1", [RULE], LOOKUP)[0]["status"] == "SKIP"


def test_compliance_checks():
    objs = [
        {"name": "APP1_HOST", "value": "10.10.10.10"},
        {"name": "gatway_198.18.1.1", "value": "10.10.10.10"},
        {"name": "any-ipv4", "value": "0.0.0.0/0", "metadata": {"readOnly": {"state": True}}},
    ]
    found = {(f["type"], f["name"]) for f in check_objects(objs, r"^(APP|NET_|HOST_|DB|DNS)")}
    assert ("NAMING", "gatway_198.18.1.1") in found and ("DUPLICATE_VALUE", "gatway_198.18.1.1") in found
    assert not any(n == "any-ipv4" for _, n in found)
    assert any(n == "any-ipv4" for _, n in
               {(f["type"], f["name"]) for f in check_objects(objs, r"^[A-Z]", include_system=True)})
    rule_found = {f["type"] for f in check_rules([{"name": "R", "logEnd": False}])}
    assert rule_found == {"RULE_LOGGING", "RULE_COMMENT"}


def test_multiple_names_in_one_rule_field():
    row = {**RULE, "src_networks": "APP1_HOST;APP1_NET"}
    app1_net = {"id": "n2", "name": "APP1_NET", "type": "Network"}
    lookup = {**LOOKUP, "network": {**LOOKUP["network"], "app1_net": app1_net}}
    assert [o["id"] for o in build_payload(row, lookup)["sourceNetworks"]["objects"]] == ["n1", "n2"]


NAT_LOOKUP = {
    "network": {"app1_host": {"id": "h1", "name": "APP1_HOST", "type": "Host"},
                "db1_host": {"id": "h2", "name": "DB1_HOST", "type": "Host"}},
    "interface": {"outside": {"id": "z2", "name": "outside", "type": "SecurityZone"}},
}
NAT_ROW = {"name": "APP1_STATIC", "nat_type": "static", "source_network": "APP1_HOST",
           "translated_network": "DB1_HOST", "destination_interface": "outside"}


def test_nat_payload_and_idempotency():
    body = build_nat_payload(NAT_ROW, NAT_LOOKUP)
    assert body["type"] == "FTDManualNatRule" and body["natType"] == "STATIC"
    assert body["description"] == "APP1_STATIC" and body["destinationInterface"]["id"] == "z2"
    assert "name" not in body  # FMC manual NAT rules have no name field
    client = FakeClient({"policy/ftdnatpolicies/nat-1/manualnatrules": [{"description": "app1_static"}]})
    assert create_nat_rules(client, "nat-1", [NAT_ROW], NAT_LOOKUP)[0]["status"] == "SKIP"
    client = FakeClient()
    assert create_nat_rules(client, "nat-1", [NAT_ROW], NAT_LOOKUP)[0]["status"] == "CREATED"
    assert client.posts[0][0].endswith("/policy/ftdnatpolicies/nat-1/manualnatrules")
