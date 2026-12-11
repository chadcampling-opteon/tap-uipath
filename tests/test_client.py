"""Tests for REST client SSL / session behaviour."""

from __future__ import annotations

import os

from tap_uipath.client import _requests_verify_from_env


def test_requests_verify_from_env_prefers_requests_ca_bundle(monkeypatch) -> None:
    monkeypatch.setenv("REQUESTS_CA_BUNDLE", "/etc/ssl/certs/ca-bundle.crt")
    monkeypatch.setenv("SSL_CERT_FILE", "C:\\other\\bundle.crt")
    assert _requests_verify_from_env() == "/etc/ssl/certs/ca-bundle.crt"


def test_requests_verify_from_env_true_when_unset(monkeypatch) -> None:
    monkeypatch.delenv("REQUESTS_CA_BUNDLE", raising=False)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    assert _requests_verify_from_env() is True
