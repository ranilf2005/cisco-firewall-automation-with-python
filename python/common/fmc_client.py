# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
"""Small Cisco Secure Firewall Management Center (FMC) REST API client.

- Authenticates with /api/fmc_platform/v1/auth/generatetoken and keeps the token.
- Refreshes the token once on HTTP 401, then logs in again if needed.
- Retries HTTP 429 (FMC allows ~120 requests per minute) with back-off.
- Pages through list endpoints (limit up to 1000).
- Never logs passwords or tokens.
"""

from __future__ import annotations

import time
from typing import Any

import requests
import urllib3

from common.config import Settings
from common.logger import get_logger

log = get_logger(__name__)

AUTH_PATH = "/api/fmc_platform/v1/auth/generatetoken"
REFRESH_PATH = "/api/fmc_platform/v1/auth/refreshtoken"
DOMAIN_PATH = "/api/fmc_platform/v1/info/domain"
PAGE_LIMIT = 1000


class FMCError(RuntimeError):
    """Raised for FMC API errors. The message never contains credentials."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class FMCClient:
    def __init__(
        self,
        settings: Settings,
        session: requests.Session | None = None,
        timeout: int = 30,
        max_retries: int = 4,
    ):
        self.settings = settings
        self.session = session or requests.Session()
        self.session.verify = settings.verify_ssl
        self.timeout = timeout
        self.max_retries = max_retries
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._token_domain: str | None = None
        self._domain_uuid: str | None = settings.domain_uuid or None
        if not settings.verify_ssl:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            log.warning("VERIFY_SSL=false: certificate checks are OFF. Use this only in a lab.")

    # ---- authentication -------------------------------------------------
    def authenticate(self) -> None:
        resp = self.session.post(
            self.settings.fmc_host + AUTH_PATH,
            auth=(self.settings.fmc_username, self.settings.fmc_password),
            timeout=self.timeout,
        )
        if resp.status_code != 204:
            raise FMCError(
                f"Authentication failed (HTTP {resp.status_code}). Check FMC_HOST, FMC_USERNAME and FMC_PASSWORD.",
                resp.status_code,
            )
        self._store_tokens(resp)
        log.info("Authenticated to FMC")

    def _store_tokens(self, resp: requests.Response) -> None:
        self._access_token = resp.headers.get("X-auth-access-token")
        self._refresh_token = resp.headers.get("X-auth-refresh-token")
        self._token_domain = resp.headers.get("DOMAIN_UUID")
        if not self._access_token:
            raise FMCError("FMC did not return an access token.")

    def _refresh(self) -> None:
        if self._refresh_token:
            resp = self.session.post(
                self.settings.fmc_host + REFRESH_PATH,
                headers={
                    "X-auth-access-token": self._access_token or "",
                    "X-auth-refresh-token": self._refresh_token,
                },
                timeout=self.timeout,
            )
            if resp.status_code == 204:
                self._store_tokens(resp)
                log.info("FMC token refreshed")
                return
        self.authenticate()

    # ---- domain ---------------------------------------------------------
    @property
    def domain_uuid(self) -> str:
        if not self._domain_uuid:
            if self._access_token is None:
                self.authenticate()
            self._domain_uuid = self._token_domain
        if not self._domain_uuid:
            raise FMCError("Could not determine the domain UUID. Set FMC_DOMAIN_UUID in python/.env.")
        return self._domain_uuid

    def config_path(self, suffix: str) -> str:
        return f"/api/fmc_config/v1/domain/{self.domain_uuid}/{suffix.lstrip('/')}"

    # ---- requests -------------------------------------------------------
    def request(self, method: str, path: str, params: dict | None = None, json: Any = None) -> Any:
        if self._access_token is None:
            self.authenticate()
        refreshed = False
        for attempt in range(self.max_retries + 1):
            resp = self.session.request(
                method,
                self.settings.fmc_host + path,
                params=params,
                json=json,
                headers={"X-auth-access-token": self._access_token or "", "Accept": "application/json"},
                timeout=self.timeout,
            )
            if resp.status_code == 401 and not refreshed:
                refreshed = True
                self._refresh()
                continue
            if resp.status_code == 429 and attempt < self.max_retries:
                wait = float(resp.headers.get("Retry-After", 2 ** attempt))
                log.warning("FMC rate limit reached; retrying in %.0fs", wait)
                time.sleep(wait)
                continue
            if resp.status_code >= 400:
                detail = _error_text(resp)
                raise FMCError(f"{method} {path} failed (HTTP {resp.status_code}): {detail}", resp.status_code)
            return resp.json() if resp.content else {}
        raise FMCError(f"{method} {path} failed after {self.max_retries} retries", 429)

    def get(self, path: str, params: dict | None = None) -> Any:
        return self.request("GET", path, params=params)

    def post(self, path: str, json: Any, params: dict | None = None) -> Any:
        return self.request("POST", path, params=params, json=json)

    def get_all(self, path: str, expanded: bool = True) -> list[dict]:
        """Return every item from a paged list endpoint."""
        items: list[dict] = []
        offset = 0
        while True:
            params = {"limit": PAGE_LIMIT, "offset": offset}
            if expanded:
                params["expanded"] = "true"
            page = self.get(path, params=params)
            batch = page.get("items", []) or []
            items.extend(batch)
            paging = page.get("paging", {}) or {}
            if len(batch) < PAGE_LIMIT or not paging.get("next"):
                return items
            offset += PAGE_LIMIT

    # ---- convenience ----------------------------------------------------
    def get_domains(self) -> list[dict]:
        return self.get(DOMAIN_PATH).get("items", []) or []

    def get_all_config(self, suffix: str, expanded: bool = True) -> list[dict]:
        return self.get_all(self.config_path(suffix), expanded=expanded)


def _error_text(resp: requests.Response) -> str:
    try:
        body = resp.json()
        msgs = [m.get("description", "") for m in body.get("error", {}).get("messages", [])]
        text = "; ".join(m for m in msgs if m)
        if text:
            return text
    except ValueError:
        pass
    return (resp.text or "").strip()[:300] or resp.reason or "no details"
