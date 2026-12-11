"""Tests for folder-scoped 403 handling."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from singer_sdk.exceptions import FatalAPIError

from tap_uipath.streams import ProcessesStream
from tap_uipath.tap import TapUiPath

SAMPLE_CONFIG = {
    "client_id": "test-client-id",
    "client_secret": "test-client-secret",
    "organization": "my-org",
    "tenant": "dev",
}


def test_validate_response_skips_forbidden_folder_by_default() -> None:
    tap = TapUiPath(config=SAMPLE_CONFIG)
    stream = ProcessesStream(tap)
    response = MagicMock()
    response.status_code = 403
    response.url = "https://example.com/Processes"
    response.text = "forbidden"
    response.request.headers = {"X-UIPATH-FolderPath": "Shared"}

    stream.validate_response(response)


def test_validate_response_raises_when_skip_forbidden_disabled() -> None:
    tap = TapUiPath(config={**SAMPLE_CONFIG, "skip_forbidden_folders": False})
    stream = ProcessesStream(tap)
    response = MagicMock()
    response.status_code = 403
    response.url = "https://example.com/Processes"
    response.text = "forbidden"
    response.request.headers = {"X-UIPATH-FolderPath": "Shared"}
    response.url = "https://example.com/Processes"
    response.text = "forbidden"
    stream.response_error_message = MagicMock(return_value="403 forbidden")

    with pytest.raises(FatalAPIError):
        stream.validate_response(response)
