"""REST client handling, including UiPathStream base class."""

from __future__ import annotations

import decimal
import os
import sys
from functools import cached_property
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, ClassVar

from singer_sdk.helpers.jsonpath import extract_jsonpath
from singer_sdk.streams import RESTStream

from tap_uipath.auth import DEFAULT_TOKEN_URL, UiPathAuthenticator
from tap_uipath.pagination import ODataOffsetPaginator
from tap_uipath.schema import OPENAPI_SOURCE, with_folder_context

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    import requests
    from singer_sdk.helpers.types import Auth, Context
    from singer_sdk.pagination import BaseAPIPaginator
    from singer_sdk.streams.rest import HTTPRequest, PageContext


DEFAULT_API_HOST = "https://cloud.uipath.com"
DEFAULT_PAGE_SIZE = 100


def _requests_verify_from_env() -> bool | str:
    """Match ``requests.Session.request()`` CA resolution for ``Session.send()``."""
    ca = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    return ca if ca else True


class UiPathStream(RESTStream):
    """Base stream for UiPath Orchestrator OData endpoints."""

    records_jsonpath = "$.value[*]"
    next_page_token_jsonpath = None
    page_size: ClassVar[int] = DEFAULT_PAGE_SIZE
    openapi_component: ClassVar[str]
    folder_scoped: ClassVar[bool] = False
    odata_orderby: ClassVar[str | None] = None
    odata_expand: ClassVar[str | None] = None

    @override
    @property
    def url_base(self) -> str:
        """Tenant-scoped Orchestrator OData root."""
        if api_url := self.config.get("api_url"):
            return str(api_url).rstrip("/")

        host = str(self.config.get("api_host") or DEFAULT_API_HOST).rstrip("/")
        organization = self.config["organization"]
        tenant = self.config["tenant"]
        return f"{host}/{organization}/{tenant}/orchestrator_/odata"

    @override
    @cached_property
    def authenticator(self) -> Auth:
        """OAuth2 client-credentials authenticator."""
        return UiPathAuthenticator(
            client_id=self.config["client_id"],
            client_secret=self.config["client_secret"],
            auth_endpoint=str(self.config.get("access_token_url") or DEFAULT_TOKEN_URL),
            oauth_scopes=self.config.get("oauth_scopes"),
        )

    @property
    @override
    def http_headers(self) -> dict:
        """Default Accept header for OData JSON."""
        return {"Accept": "application/json"}

    @property
    @override
    def requests_session(self) -> requests.Session:
        """REST session with env CA bundle (``Session.send`` does not merge env by default)."""
        session = super().requests_session
        session.verify = _requests_verify_from_env()
        return session

    @override
    def get_new_paginator(self) -> BaseAPIPaginator:
        """OData ``$skip`` / ``$top`` paginator."""
        return ODataOffsetPaginator(start_value=0, page_size=self.page_size)

    @override
    def get_http_request(self, *, page: PageContext[Any]) -> HTTPRequest:
        """Build the HTTP request; set folder header for folder-scoped streams."""
        request = super().get_http_request(page=page)
        context = page.stream_context
        if self.folder_scoped and context:
            folder_path = context.get("folder_path")
            if folder_path:
                request.headers["X-UIPATH-FolderPath"] = str(folder_path)
            elif folder_key := context.get("folder_key"):
                request.headers["X-UIPATH-FolderKey"] = str(folder_key)
        return request

    def _odata_datetime(self, value: datetime) -> str:
        """Format a bookmark timestamp for OData filters."""
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")

    def build_incremental_filter(self, starting: datetime) -> str | None:  # noqa: ARG002
        """Override on incremental streams to return an OData ``$filter`` clause."""
        return None

    @override
    def get_url_params(
        self,
        context: Context | None,
        next_page_token: Any | None,
    ) -> dict[str, Any]:
        """OData query parameters including pagination and incremental filters."""
        params: dict[str, Any] = {
            "$top": self.page_size,
            "$skip": next_page_token or 0,
        }
        if self.odata_orderby:
            params["$orderby"] = self.odata_orderby
        if self.odata_expand:
            params["$expand"] = self.odata_expand

        if self.replication_key:
            starting = self.get_starting_timestamp(context)
            if starting and (flt := self.build_incremental_filter(starting)):
                params["$filter"] = flt
        return params

    @override
    def parse_response(self, response: requests.Response) -> Iterable[dict]:
        """Yield OData ``value`` array records."""
        yield from extract_jsonpath(
            self.records_jsonpath,
            input=response.json(parse_float=decimal.Decimal),
        )

    @override
    def post_process(
        self,
        row: dict,
        context: Context | None = None,
    ) -> dict | None:
        """Attach folder lineage fields for folder-scoped streams."""
        if self.folder_scoped and context:
            return {
                **row,
                "folder_path": context.get("folder_path"),
                "folder_key": context.get("folder_key"),
                "folder_id": context.get("folder_id"),
            }
        return row

    @property
    @override
    def schema(self) -> dict:
        """Load OpenAPI component schema; add folder lineage for child streams."""
        resolved = OPENAPI_SOURCE.get_schema(
            self.openapi_component,
            key_properties=self.primary_keys,
        )
        if self.folder_scoped:
            return with_folder_context(resolved)
        return resolved


class UiPathFolderScopedStream(UiPathStream):
    """Stream that iterates once per accessible Orchestrator folder."""

    folder_scoped: ClassVar[bool] = True
    state_partitioning_keys: ClassVar[list[str]] = ["folder_path"]

    @override
    def validate_response(self, response: requests.Response) -> None:
        """Skip folders the client cannot access instead of failing the full sync."""
        if (
            response.status_code == HTTPStatus.FORBIDDEN
            and self.config.get("skip_forbidden_folders", True)
        ):
            folder = (
                response.request.headers.get("X-UIPATH-FolderPath")
                or response.request.headers.get("X-UIPATH-FolderKey")
                or "unknown"
            )
            self.logger.warning(
                "Skipping stream '%s' for folder %s: %s",
                self.name,
                folder,
                self.response_error_message(response),
            )
            return
        super().validate_response(response)
