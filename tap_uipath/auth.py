"""UiPath OAuth2 client-credentials authentication."""

from __future__ import annotations

import sys

from singer_sdk.authenticators import OAuthAuthenticator, SingletonMeta

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

DEFAULT_TOKEN_URL = "https://cloud.uipath.com/identity_/connect/token"


class UiPathAuthenticator(OAuthAuthenticator, metaclass=SingletonMeta):
    """OAuth2 client-credentials authenticator for UiPath Identity Server."""

    @override
    @property
    def oauth_request_body(self) -> dict:
        """Form body for the client_credentials token request."""
        body: dict[str, str] = {
            "grant_type": "client_credentials",
            "client_id": self.client_id or "",
            "client_secret": self.client_secret or "",
        }
        if self.oauth_scopes:
            body["scope"] = self.oauth_scopes
        return body
