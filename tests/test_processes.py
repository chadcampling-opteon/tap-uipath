"""Tests for feed-partitioned processes stream."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from singer_sdk.exceptions import FatalAPIError

from tap_uipath.streams import TENANT_FEED_ID, ProcessesStream
from tap_uipath.tap import TapUiPath

SAMPLE_CONFIG = {
    "client_id": "test-client-id",
    "client_secret": "test-client-secret",
    "organization": "my-org",
    "tenant": "dev",
}


def _stream(**config_overrides) -> ProcessesStream:
    tap = TapUiPath(config={**SAMPLE_CONFIG, **config_overrides})
    return ProcessesStream(tap)


def test_partitions_dedupe_shared_feed_and_include_tenant(monkeypatch) -> None:
    stream = _stream()
    monkeypatch.setattr(
        stream,
        "iter_folders",
        lambda: [
            {"Id": 1, "FullyQualifiedName": "Projects_CitizenDevelopers"},
            {"Id": 2, "FullyQualifiedName": "Projects_CitizenDevelopers/CD_Finance"},
            {"Id": 3, "FullyQualifiedName": "SpecialProjects"},
            {"Id": 4, "FullyQualifiedName": "Shared"},
        ],
    )

    def fake_feed(folder_id: int, folder_path: str) -> str | None:  # noqa: ARG001
        mapping = {
            1: "feed-shared",
            2: "feed-shared",
            3: "feed-special",
            4: None,
        }
        return mapping[folder_id]

    monkeypatch.setattr(stream, "get_folder_feed_id", fake_feed)

    partitions = stream.partitions
    assert partitions is not None
    assert partitions[0] == {"feed_id": TENANT_FEED_ID, "folder_paths": []}
    assert {
        "feed_id": "feed-shared",
        "folder_paths": [
            "Projects_CitizenDevelopers",
            "Projects_CitizenDevelopers/CD_Finance",
        ],
    } in partitions
    assert {
        "feed_id": "feed-special",
        "folder_paths": ["SpecialProjects"],
    } in partitions
    assert len(partitions) == 3


def test_get_url_params_includes_feed_id_only_for_folder_feeds() -> None:
    stream = _stream()
    tenant_params = stream.get_url_params({"feed_id": TENANT_FEED_ID}, 0)
    assert "feedId" not in tenant_params

    folder_params = stream.get_url_params({"feed_id": "feed-special"}, 0)
    assert folder_params["feedId"] == "feed-special"


def test_post_process_sets_tenant_feed_id_empty_string() -> None:
    stream = _stream()
    row = stream.post_process({"Key": "pkg:1.0.0"}, {"feed_id": TENANT_FEED_ID})
    assert row is not None
    assert row["feed_id"] == ""
    assert row["folder_paths"] == []

    row = stream.post_process(
        {"Key": "pkg:1.0.0"},
        {"feed_id": "feed-special", "folder_paths": ["SpecialProjects"]},
    )
    assert row is not None
    assert row["feed_id"] == "feed-special"
    assert row["folder_paths"] == ["SpecialProjects"]


def test_api_url_base_derived_from_odata() -> None:
    stream = _stream()
    assert stream.url_base.endswith("/orchestrator_/odata")
    assert stream.api_url_base.endswith("/orchestrator_/api")


def test_validate_response_skips_forbidden_feed_by_default() -> None:
    stream = _stream()
    response = MagicMock()
    response.status_code = 403
    response.url = "https://example.com/Processes"
    response.text = "forbidden"
    response.request.headers = {}
    stream.validate_response(response)


def test_validate_response_raises_when_skip_forbidden_disabled() -> None:
    stream = _stream(skip_forbidden_folders=False)
    response = MagicMock()
    response.status_code = 403
    response.url = "https://example.com/Processes"
    response.text = "forbidden"
    response.request.headers = {}
    stream.response_error_message = MagicMock(return_value="403 forbidden")

    with pytest.raises(FatalAPIError):
        stream.validate_response(response)
