"""Discovery and about smoke tests (no live API)."""

from __future__ import annotations

from tap_uipath.tap import TapUiPath

SAMPLE_CONFIG = {
    "client_id": "test-client-id",
    "client_secret": "test-client-secret",
    "organization": "my-org",
    "tenant": "dev",
    "start_date": "2023-07-01T00:00:00Z",
    "folder_paths": ["Default"],
}


def test_discover_catalog_has_expected_streams() -> None:
    tap = TapUiPath(config=SAMPLE_CONFIG)
    names = sorted(s.name for s in tap.discover_streams())
    assert names == [
        "folders",
        "jobs",
        "processes",
        "queue_definitions",
        "queue_items",
        "releases",
    ]


def test_folder_scoped_streams_include_lineage_fields() -> None:
    tap = TapUiPath(config=SAMPLE_CONFIG)
    jobs = next(s for s in tap.discover_streams() if s.name == "jobs")
    props = jobs.schema["properties"]
    assert "folder_path" in props
    assert "Robot" in props
    assert "object" in (
        props["Robot"]["type"]
        if isinstance(props["Robot"]["type"], list)
        else [props["Robot"]["type"]]
    )


def test_processes_stream_is_feed_scoped() -> None:
    tap = TapUiPath(config=SAMPLE_CONFIG)
    processes = next(s for s in tap.discover_streams() if s.name == "processes")
    assert processes.primary_keys == ("Key", "feed_id")
    assert getattr(processes, "parent_stream_type", None) is None
    props = processes.schema["properties"]
    assert "feed_id" in props
    assert "folder_paths" in props
    assert "folder_path" not in props
