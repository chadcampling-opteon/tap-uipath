"""UiPath tap class."""

from __future__ import annotations

import sys

from singer_sdk import Tap
from singer_sdk import typing as th

from tap_uipath import streams
from tap_uipath.auth import DEFAULT_TOKEN_URL
from tap_uipath.client import DEFAULT_API_HOST, UiPathStream

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override


class TapUiPath(Tap):
    """Singer tap for UiPath Orchestrator OpenAPI / OData."""

    name = "tap-uipath"

    config_jsonschema = th.PropertiesList(
        th.Property(
            "client_id",
            th.StringType(nullable=False),
            required=True,
            secret=True,
            title="Client ID",
            description="OAuth client ID for the UiPath external application",
        ),
        th.Property(
            "client_secret",
            th.StringType(nullable=False),
            required=True,
            secret=True,
            title="Client Secret",
            description="OAuth client secret for the UiPath external application",
        ),
        th.Property(
            "organization",
            th.StringType(nullable=False),
            required=True,
            title="Organization",
            description="UiPath Automation Cloud organization name (URL segment)",
        ),
        th.Property(
            "tenant",
            th.StringType(nullable=False),
            required=True,
            title="Tenant",
            description="UiPath tenant name (URL segment), e.g. prod or dev",
        ),
        th.Property(
            "api_host",
            th.StringType(nullable=True),
            title="API Host",
            default=DEFAULT_API_HOST,
            description="UiPath cloud host (default https://cloud.uipath.com)",
        ),
        th.Property(
            "api_url",
            th.StringType(nullable=True),
            title="API URL",
            description=(
                "Optional full OData base URL override "
                "(…/orchestrator_/odata). When set, organization/tenant are unused for requests."
            ),
        ),
        th.Property(
            "access_token_url",
            th.StringType(nullable=True),
            title="Access Token URL",
            default=DEFAULT_TOKEN_URL,
            description="UiPath Identity Server token endpoint",
        ),
        th.Property(
            "oauth_scopes",
            th.StringType(nullable=True),
            title="OAuth Scopes",
            description="Optional space-separated OAuth scopes for client_credentials",
        ),
        th.Property(
            "start_date",
            th.DateTimeType(nullable=True),
            title="Start Date",
            description="Earliest CreationTime to sync for incremental streams",
        ),
        th.Property(
            "folder_paths",
            th.ArrayType(th.StringType(nullable=False), nullable=True),
            title="Folder Paths",
            description=(
                "Optional allowlist of FullyQualifiedName folder paths. "
                "Empty/omitted = all folders accessible to the client."
            ),
        ),
        th.Property(
            "folders_header_path",
            th.StringType(nullable=True),
            title="Folders Header Path",
            default="Shared",
            description=(
                "X-UIPATH-FolderPath used when listing /Folders. "
                "Set empty string to omit the header."
            ),
        ),
        th.Property(
            "skip_forbidden_folders",
            th.BooleanType(nullable=True),
            title="Skip Forbidden Folders",
            default=True,
            description=(
                "When true, HTTP 403 on folder-scoped streams logs a warning and "
                "skips that folder instead of failing the tap."
            ),
        ),
    ).to_dict()

    @override
    def discover_streams(self) -> list[UiPathStream]:
        """Return discovered streams (folders first as parent)."""
        return [
            streams.FoldersStream(self),
            streams.QueueDefinitionsStream(self),
            streams.QueueItemsStream(self),
            streams.JobsStream(self),
            streams.ProcessesStream(self),
            streams.ReleasesStream(self),
        ]


if __name__ == "__main__":
    TapUiPath.cli()
