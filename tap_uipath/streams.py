"""Stream type classes for tap-uipath."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Any, ClassVar

from tap_uipath.client import UiPathFolderScopedStream, UiPathStream

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

if TYPE_CHECKING:
    from datetime import datetime

    from singer_sdk.helpers.types import Context
    from singer_sdk.streams.rest import HTTPRequest, PageContext


class FoldersStream(UiPathStream):
    """Tenant-level folder catalog (parent for folder-scoped streams)."""

    name = "folders"
    path = "/Folders"
    primary_keys: ClassVar[tuple[str, ...]] = ("Id",)
    replication_key = None
    openapi_component = "FolderDto"
    odata_orderby = "FullyQualifiedName asc, Id asc"

    @override
    def get_http_request(self, *, page: PageContext[Any]) -> HTTPRequest:
        """List folders; default folder context header is ``Shared`` (configurable)."""
        request = super().get_http_request(page=page)
        header_path = self.config.get("folders_header_path", "Shared")
        if header_path:
            request.headers["X-UIPATH-FolderPath"] = str(header_path)
        return request


    @override
    def get_child_context(
        self,
        record: dict,
        context: Context | None,  # noqa: ARG002
    ) -> dict | None:
        """Emit child context per folder, optionally filtered by ``folder_paths``."""
        folder_path = record.get("FullyQualifiedName")
        if not folder_path:
            return None

        allowlist = self.config.get("folder_paths") or []
        if allowlist and folder_path not in allowlist:
            return None

        return {
            "folder_path": folder_path,
            "folder_key": record.get("Key"),
            "folder_id": record.get("Id"),
        }


class QueueDefinitionsStream(UiPathFolderScopedStream):
    """Queue definitions within a folder."""

    name = "queue_definitions"
    path = "/QueueDefinitions"
    primary_keys: ClassVar[tuple[str, ...]] = ("Id",)
    replication_key = None
    openapi_component = "QueueDefinitionDto"
    parent_stream_type = FoldersStream
    odata_orderby = "CreationTime asc, Id asc"


class QueueItemsStream(UiPathFolderScopedStream):
    """Queue items within a folder (incremental on CreationTime)."""

    name = "queue_items"
    path = "/QueueItems"
    primary_keys: ClassVar[tuple[str, ...]] = ("Id",)
    replication_key = "CreationTime"
    openapi_component = "QueueItemDto"
    parent_stream_type = FoldersStream
    odata_orderby = "CreationTime asc, EndProcessing asc, Id asc"

    @override
    def build_incremental_filter(self, starting: datetime) -> str | None:
        """Re-process items updated after the bookmark (CreationTime or EndProcessing)."""
        ts = self._odata_datetime(starting)
        return f"EndProcessing ge {ts} or CreationTime ge {ts}"


class JobsStream(UiPathFolderScopedStream):
    """Jobs within a folder (incremental on CreationTime)."""

    name = "jobs"
    path = "/Jobs"
    primary_keys: ClassVar[tuple[str, ...]] = ("Id",)
    replication_key = "CreationTime"
    openapi_component = "JobDto"
    parent_stream_type = FoldersStream
    odata_orderby = "CreationTime asc, LastModificationTime asc, Id asc"
    odata_expand = "Robot,Machine,Release"

    @override
    def build_incremental_filter(self, starting: datetime) -> str | None:
        """Re-process jobs updated after the bookmark."""
        ts = self._odata_datetime(starting)
        return f"LastModificationTime ge {ts} or CreationTime ge {ts}"


class ProcessesStream(UiPathFolderScopedStream):
    """Published process packages visible in a folder."""

    name = "processes"
    path = "/Processes"
    primary_keys: ClassVar[tuple[str, ...]] = ("Key",)
    replication_key = None
    openapi_component = "ProcessDto"
    parent_stream_type = FoldersStream
    odata_orderby = "Published asc, Key asc"


class ReleasesStream(UiPathFolderScopedStream):
    """Process releases (deployed processes) within a folder."""

    name = "releases"
    path = "/Releases"
    primary_keys: ClassVar[tuple[str, ...]] = ("Id",)
    replication_key = "CreationTime"
    openapi_component = "ReleaseDto"
    parent_stream_type = FoldersStream
    odata_orderby = "CreationTime asc, LastModificationTime asc, Id asc"

    @override
    def build_incremental_filter(self, starting: datetime) -> str | None:
        """Re-process releases updated after the bookmark."""
        ts = self._odata_datetime(starting)
        return f"LastModificationTime ge {ts} or CreationTime ge {ts}"
