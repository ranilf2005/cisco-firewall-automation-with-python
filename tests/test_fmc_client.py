# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
import pytest
from common.fmc_client import PAGE_LIMIT, FMCClient, FMCError
from conftest import TOKEN_HEADERS, FakeSession


def make(settings):
    s = FakeSession()
    return FMCClient(settings, session=s), s


def test_auth_failure_has_no_password(settings):
    client, s = make(settings)
    s.add(401)
    with pytest.raises(FMCError) as exc:
        client.authenticate()
    assert "secret" not in str(exc.value)


def test_domain_from_token_and_paging(settings):
    client, s = make(settings)
    s.add(204, headers=TOKEN_HEADERS)
    s.add(200, {"items": [{"name": str(i)} for i in range(PAGE_LIMIT)], "paging": {"next": ["x"]}})
    s.add(200, {"items": [{"name": "last"}], "paging": {}})
    items = client.get_all_config("object/hosts")
    assert len(items) == PAGE_LIMIT + 1
    assert "/domain/dom-1/object/hosts" in s.calls[1][1]
    assert s.calls[2][2]["params"]["offset"] == PAGE_LIMIT


def test_refresh_on_401_then_retry(settings):
    client, s = make(settings)
    s.add(204, headers=TOKEN_HEADERS)
    s.add(401)
    s.add(204, headers={**TOKEN_HEADERS, "X-auth-access-token": "tok2"})
    s.add(200, {"ok": True})
    assert client.get("/x") == {"ok": True}
    assert s.calls[3][2]["headers"]["X-auth-access-token"] == "tok2"


def test_rate_limit_retry(settings, monkeypatch):
    monkeypatch.setattr("common.fmc_client.time.sleep", lambda _: None)
    client, s = make(settings)
    s.add(204, headers=TOKEN_HEADERS)
    s.add(429, headers={"Retry-After": "1"})
    s.add(200, {"ok": 1})
    assert client.get("/x") == {"ok": 1}


def test_error_message_from_fmc(settings):
    client, s = make(settings)
    s.add(204, headers=TOKEN_HEADERS)
    s.add(400, {"error": {"messages": [{"description": "Duplicate name"}]}})
    with pytest.raises(FMCError, match="Duplicate name"):
        client.post("/x", json={})
