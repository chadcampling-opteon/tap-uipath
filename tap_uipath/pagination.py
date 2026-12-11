"""OData offset pagination for UiPath Orchestrator list endpoints."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from singer_sdk.pagination import OffsetPaginator

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

if TYPE_CHECKING:
    import requests


class ODataOffsetPaginator(OffsetPaginator):
    """Advance ``$skip`` until a page returns fewer than ``page_size`` records."""

    @override
    def has_more(self, response: requests.Response) -> bool:
        """Return True when the page is full (more records likely remain)."""
        payload = response.json()
        records = payload.get("value") if isinstance(payload, dict) else None
        if not isinstance(records, list):
            return False
        return len(records) >= self.page_size
