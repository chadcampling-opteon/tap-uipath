"""Vendored UiPath Orchestrator OpenAPI assets."""

from __future__ import annotations

from importlib import resources

OPENAPI_SPEC = resources.files(__package__).joinpath("public.json")
