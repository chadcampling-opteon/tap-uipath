"""Unit tests for OData pagination and folder child context."""

from __future__ import annotations

from unittest.mock import MagicMock

from tap_uipath.pagination import ODataOffsetPaginator
from tap_uipath.streams import FoldersStream
from tap_uipath.tap import TapUiPath


def _response(value: list) -> MagicMock:
    resp = MagicMock()
    resp.json.return_value = {"value": value}
    return resp


def test_odata_paginator_stops_on_short_page() -> None:
    paginator = ODataOffsetPaginator(start_value=0, page_size=100)
    assert paginator.has_more(_response([{"Id": i} for i in range(100)])) is True
    assert paginator.has_more(_response([{"Id": 1}])) is False
    assert paginator.has_more(_response([])) is False


def test_folders_child_context_respects_allowlist() -> None:
    tap = TapUiPath(
        config={
            "client_id": "x",
            "client_secret": "y",
            "organization": "org",
            "tenant": "dev",
            "folder_paths": ["Finance/Invoices"],
        }
    )
    stream = FoldersStream(tap)
    allowed = stream.get_child_context(
        {
            "Id": 1,
            "Key": "k1",
            "FullyQualifiedName": "Finance/Invoices",
        },
        None,
    )
    skipped = stream.get_child_context(
        {
            "Id": 2,
            "Key": "k2",
            "FullyQualifiedName": "Other",
        },
        None,
    )
    assert allowed == {
        "folder_path": "Finance/Invoices",
        "folder_key": "k1",
        "folder_id": 1,
    }
    assert skipped is None
