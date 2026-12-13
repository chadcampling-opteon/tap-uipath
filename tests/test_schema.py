"""Unit tests for OpenAPI schema preprocessing."""

from __future__ import annotations

import logging

from singer_sdk.helpers._typing import conform_record_data_types  # noqa: PLC2701
from singer_sdk.helpers.conform import TypeConformanceLevel

from tap_uipath.schema import (
    OPENAPI_SOURCE,
    STREAM_SCHEMA_KEYS,
    UiPathOpenAPINormalizer,
    with_feed_context,
    with_folder_context,
)


def test_normalizer_strips_enums() -> None:
    """Enums from OpenAPI must not survive preprocessing (target validation risk)."""
    normalizer = UiPathOpenAPINormalizer()
    schema = {
        "type": "object",
        "properties": {
            "Id": {"type": "integer"},
            "State": {
                "type": "string",
                "enum": ["Pending", "Running", "Successful"],
            },
        },
    }
    result = normalizer.preprocess_schema(schema, key_properties=["Id"])
    assert "enum" not in result["properties"]["State"]
    assert result["properties"]["State"]["type"] == ["string", "null"]
    # Primary key stays non-null
    assert result["properties"]["Id"]["type"] == "integer" or result["properties"][
        "Id"
    ].get("type") == ["integer"]


def test_normalizer_strips_length_bounds() -> None:
    """maxLength/minLength must not survive (UiPath OpenAPI understates real values)."""
    normalizer = UiPathOpenAPINormalizer()
    schema = {
        "type": "object",
        "properties": {
            "Name": {"type": "string", "maxLength": 19, "minLength": 0},
            "Robot": {
                "type": "object",
                "properties": {
                    "Name": {"type": "string", "maxLength": 19},
                },
            },
        },
    }
    result = normalizer.preprocess_schema(schema, key_properties=[])
    assert "maxLength" not in result["properties"]["Name"]
    assert "minLength" not in result["properties"]["Name"]
    assert "maxLength" not in result["properties"]["Robot"]["properties"]["Name"]


def test_job_robot_name_has_no_max_length() -> None:
    """Live Robot.Name values exceed OpenAPI maxLength 19; schema must not enforce it."""
    schema = OPENAPI_SOURCE.get_schema("JobDto", key_properties=["Id"])
    robot_name = schema["properties"]["Robot"]["properties"]["Name"]
    assert "maxLength" not in robot_name
    assert "minLength" not in robot_name


def test_openapi_components_load_for_all_streams() -> None:
    """Vendored public.json must resolve every stream component."""
    for stream_name, component in STREAM_SCHEMA_KEYS.items():
        schema = OPENAPI_SOURCE.get_schema(component, key_properties=["Id"])
        assert schema.get("type") in ("object", ["object"], ["object", "null"])
        assert "properties" in schema
        assert schema["properties"], f"{stream_name}/{component} has no properties"


def test_job_dto_keeps_nested_robot_object() -> None:
    """Nested objects stay objects (not forced to string) by default."""
    schema = OPENAPI_SOURCE.get_schema("JobDto", key_properties=["Id"])
    robot = schema["properties"]["Robot"]
    assert "object" in (robot.get("type") if isinstance(robot.get("type"), list) else [robot.get("type")])


def test_nested_objects_allow_additional_properties() -> None:
    """Nested objects (and array items) accept keys the spec omits; the root does not."""
    normalizer = UiPathOpenAPINormalizer()
    schema = {
        "type": "object",
        "properties": {
            "Id": {"type": "integer"},
            "Robot": {"type": "object", "properties": {"Name": {"type": "string"}}},
            "Tags": {
                "type": "array",
                "items": {"type": "object", "properties": {"Name": {"type": "string"}}},
            },
            "SpecificContent": {"type": "object", "additionalProperties": {}},
        },
    }
    result = normalizer.preprocess_schema(schema, key_properties=["Id"])
    assert "additionalProperties" not in result
    assert result["properties"]["Robot"]["additionalProperties"] is True
    assert result["properties"]["Tags"]["items"]["additionalProperties"] is True
    assert result["properties"]["SpecificContent"]["additionalProperties"] == {}


def test_conform_keeps_nested_extra_keys_and_drops_root_extras() -> None:
    """Undocumented nested keys survive conformance; undeclared root keys are dropped."""
    schema = OPENAPI_SOURCE.get_schema("JobDto", key_properties=["Id"])
    record = {
        "Id": 1,
        "ProjectKey": "undeclared",
        "Robot": {"Name": "bot", "RobotEnvironments": "Production"},
    }
    result = conform_record_data_types(
        "jobs",
        record,
        schema,
        TypeConformanceLevel.RECURSIVE,
        logging.getLogger(__name__),
    )
    assert "ProjectKey" not in result
    assert result["Robot"]["RobotEnvironments"] == "Production"


def test_with_folder_context_adds_lineage_fields() -> None:
    """Folder-scoped streams gain folder_path / folder_key / folder_id."""
    base = {"type": "object", "properties": {"Id": {"type": "integer"}}}
    merged = with_folder_context(base)
    assert "folder_path" in merged["properties"]
    assert "folder_key" in merged["properties"]
    assert "folder_id" in merged["properties"]


def test_with_feed_context_adds_lineage_fields() -> None:
    """Feed-scoped streams gain feed_id and folder_paths."""
    base = {"type": "object", "properties": {"Key": {"type": "string"}}}
    merged = with_feed_context(base)
    assert "feed_id" in merged["properties"]
    assert "folder_paths" in merged["properties"]
