"""OpenAPI schema loading and warehouse-safe preprocessing for UiPath."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from singer_sdk import OpenAPISchema
from singer_sdk.schema.source import OpenAPISchemaNormalizer

from tap_uipath.openapi import OPENAPI_SPEC

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

if TYPE_CHECKING:
    from collections.abc import Sequence

    from singer_sdk.schema.source import Schema

# OpenAPI component keys in orchestrator_/openapi/public.json
STREAM_SCHEMA_KEYS: dict[str, str] = {
    "folders": "FolderDto",
    "jobs": "JobDto",
    "queue_items": "QueueItemDto",
    "queue_definitions": "QueueDefinitionDto",
    "processes": "ProcessDto",
    "releases": "ReleaseDto",
}

# UiPath OpenAPI often documents tighter bounds than Orchestrator actually stores
# (e.g. Robot.Name maxLength 19 vs real attended robot names). Targets that enforce
# JSON Schema reject those records; strip validation-only constraints like enum/pattern.
_VALIDATION_ONLY_KEYS: tuple[str, ...] = (
    "maxLength",
    "minLength",
    "maximum",
    "minimum",
    "exclusiveMaximum",
    "exclusiveMinimum",
    "multipleOf",
    "maxItems",
    "minItems",
    "maxProperties",
    "minProperties",
    "uniqueItems",
)


class UiPathOpenAPINormalizer(OpenAPISchemaNormalizer):
    """Relax OpenAPI schemas for Singer + target validation.

    The base ``OpenAPISchemaNormalizer`` already:
    - strips ``enum`` / ``pattern`` (avoids false validation failures)
    - widens nullability for non-key properties
    - unwraps OpenAPI nullable / oneOf patterns

    This subclass also strips length / numeric / collection bounds that UiPath's
    published OpenAPI frequently understates relative to live API payloads.

    Nested objects are kept as objects (target can add columns / coerce types).
    Nested objects also allow ``additionalProperties`` so keys the API returns but
    the spec omits (e.g. ``Robot.RobotEnvironments``) survive record conformance.
    The root stays strict: undeclared top-level fields have no target column.
    """

    @override
    def handle_object(
        self,
        schema: Schema,
        *,
        key_properties: Sequence[str] = (),
    ) -> Schema:
        """Normalize an object, then open up its nested object children."""
        result = super().handle_object(schema, key_properties=key_properties)
        for prop_schema in result.get("properties", {}).values():
            _allow_additional_properties(prop_schema)
        return result

    @override
    def normalize_schema(
        self,
        schema: Schema,
        *,
        key_properties: Sequence[str] = (),
    ) -> Schema:
        """Normalize then drop validation-only bounds at every nesting level."""
        result = super().normalize_schema(schema, key_properties=key_properties)
        for key in _VALIDATION_ONLY_KEYS:
            result.pop(key, None)
        return result


def _types(schema: Schema) -> list[str]:
    raw = schema.get("type", [])
    return [raw] if isinstance(raw, str) else list(raw)


def _allow_additional_properties(schema: Schema) -> None:
    """Default ``additionalProperties`` to true on an object or array-of-object schema."""
    types = _types(schema)
    if "object" in types and "properties" in schema:
        schema.setdefault("additionalProperties", True)
    elif "array" in types and isinstance(items := schema.get("items"), dict):
        _allow_additional_properties(items)


OPENAPI_SOURCE = OpenAPISchema(
    OPENAPI_SPEC,
    preprocessor=UiPathOpenAPINormalizer(),
)


FOLDER_CONTEXT_PROPERTIES: dict = {
    "folder_path": {"type": ["string", "null"]},
    "folder_key": {"type": ["string", "null"]},
    "folder_id": {"type": ["integer", "null"]},
}

FEED_CONTEXT_PROPERTIES: dict = {
    "feed_id": {"type": ["string", "null"]},
    "folder_paths": {
        "type": ["array", "null"],
        "items": {"type": ["string", "null"]},
    },
}


def with_folder_context(schema: dict) -> dict:
    """Merge tap-only folder lineage fields into an OpenAPI-derived schema."""
    merged = dict(schema)
    properties = dict(merged.get("properties") or {})
    properties.update(FOLDER_CONTEXT_PROPERTIES)
    merged["properties"] = properties
    return merged


def with_feed_context(schema: dict) -> dict:
    """Merge tap-only package-feed lineage fields into an OpenAPI-derived schema."""
    merged = dict(schema)
    properties = dict(merged.get("properties") or {})
    properties.update(FEED_CONTEXT_PROPERTIES)
    merged["properties"] = properties
    return merged
