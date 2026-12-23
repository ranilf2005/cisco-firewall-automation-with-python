# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""Offline test helpers: a fake FMC so no real firewall is needed."""

from __future__ import annotations

import pytest
from common.config import Settings


class FakeResponse:
    def __init__(self, status=200, json_body=None, headers=None):
        self.status_code = status
        self._json = json_body
        self.headers = headers or {}
        self.content = b"" if json_body is None else b"x"
        self.text = ""
        self.reason = "fake"

    def json(self):
        if self._json is None:
            raise ValueError("no body")
        return self._json


class FakeSession:
    """Replays queued responses and records every call."""

    def __init__(self):
        self.verify = True
        self.calls = []
        self.queue = []

    def add(self, status=200, json_body=None, headers=None):
        self.queue.append(FakeResponse(status, json_body, headers))

    def _next(self, method, url, **kw):
        self.calls.append((method, url, kw))
        return self.queue.pop(0)

    def post(self, url, **kw):
        return self._next("POST", url, **kw)

    def request(self, method, url, **kw):
        return self._next(method, url, **kw)


TOKEN_HEADERS = {"X-auth-access-token": "tok", "X-auth-refresh-token": "ref", "DOMAIN_UUID": "dom-1"}


@pytest.fixture
def settings(tmp_path):
    return Settings(fmc_host="https://fmc.example", fmc_username="api", fmc_password="secret",
                    access_policy_id="pol-1", nat_policy_id="nat-1", reports_dir=tmp_path)


class FakeClient:
    """Stands in for FMCClient in the create_* tests."""

    def __init__(self, tables=None):
        self.tables = tables or {}
        self.posts = []

    def config_path(self, suffix):
        return f"/api/fmc_config/v1/domain/dom-1/{suffix}"

    def get_all_config(self, suffix, expanded=True):
        return self.tables.get(suffix, [])

    def get_all(self, path, expanded=True):
        return self.tables.get(path.split("/dom-1/")[1], [])

    def get(self, path, params=None):
        return {}

    def post(self, path, json, params=None):
        self.posts.append((path, json))
        return {"id": f"id-{len(self.posts)}"}
