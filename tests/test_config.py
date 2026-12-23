# SPDX-FileCopyrightText: 2026 Cisco Systems, Inc. and its affiliates
# SPDX-License-Identifier: Apache-2.0
import pytest
from common.config import ConfigError, load_settings

VARS = ("FMC_HOST", "FMC_USERNAME", "FMC_PASSWORD", "VERIFY_SSL")


@pytest.fixture
def env(monkeypatch):
    for v in VARS:
        monkeypatch.delenv(v, raising=False)
    return monkeypatch


def test_missing_values_are_reported(env):
    with pytest.raises(ConfigError, match="Missing settings: FMC_HOST, FMC_USERNAME, FMC_PASSWORD"):
        load_settings(env_file=None)


def test_unfilled_template_placeholders_are_reported(env):
    env.setenv("FMC_HOST", "https://<your-fmc-address>")
    env.setenv("FMC_USERNAME", "<your-fmc-api-username>")
    env.setenv("FMC_PASSWORD", "<your-fmc-api-password>")
    with pytest.raises(ConfigError, match="placeholder"):
        load_settings(env_file=None)


def test_https_required_and_tls_on_by_default(env):
    env.setenv("FMC_HOST", "http://fmc.example")
    env.setenv("FMC_USERNAME", "api")
    env.setenv("FMC_PASSWORD", "S3cretValue")
    with pytest.raises(ConfigError, match="https://"):
        load_settings(env_file=None)
    env.setenv("FMC_HOST", "https://fmc.example")
    settings = load_settings(env_file=None)
    assert settings.verify_ssl is True
    assert "S3cretValue" not in repr(settings)  # password never shown
