"""MangaDex OAuth2 Personal Client authentication manager."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import httpx

from mangadex_dl.config import (
    AUTH_TOKEN_URL,
    USER_AGENT,
    AuthCredentials,
    delete_credentials,
    load_credentials,
    save_credentials,
)


class AuthError(RuntimeError):
    """Raised when authentication or token refresh fails."""


class AuthManager:
    """Handles OAuth2 password & refresh_token flows for MangaDex Personal Clients."""

    def __init__(
        self,
        credentials_path: Optional[Path] = None,
        token_url: str = AUTH_TOKEN_URL,
    ) -> None:
        self.credentials_path = credentials_path
        self.token_url = token_url
        self._creds: Optional[AuthCredentials] = load_credentials(credentials_path)

    @property
    def is_authenticated(self) -> bool:
        return self._creds is not None and bool(self._creds.refresh_token or self._creds.access_token)

    @property
    def credentials(self) -> Optional[AuthCredentials]:
        return self._creds

    async def login(
        self,
        client: httpx.AsyncClient,
        username: str,
        password: str,
        client_id: str,
        client_secret: str,
    ) -> AuthCredentials:
        """Authenticate using MangaDex Personal Client credentials and persist tokens."""
        payload = {
            "grant_type": "password",
            "username": username,
            "password": password,
            "client_id": client_id,
            "client_secret": client_secret,
        }
        resp = await client.post(
            self.token_url,
            data=payload,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": USER_AGENT,
            },
        )
        if resp.status_code != 200:
            raise AuthError(f"Login failed ({resp.status_code}): {resp.text}")

        data = resp.json()
        now = time.time()
        creds = AuthCredentials(
            client_id=client_id,
            client_secret=client_secret,
            username=username,
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            expires_at=now + float(data.get("expires_in", 900)),
            refresh_expires_at=now + float(data.get("refresh_expires_in", 2592000)),
        )
        self._creds = creds
        save_credentials(creds, self.credentials_path)
        return creds

    async def refresh(self, client: httpx.AsyncClient) -> str:
        """Refresh the access token using the stored refresh_token."""
        if not self._creds or not self._creds.refresh_token:
            raise AuthError("No refresh token available. Please run `mdx auth login`.")

        payload = {
            "grant_type": "refresh_token",
            "refresh_token": self._creds.refresh_token,
            "client_id": self._creds.client_id,
            "client_secret": self._creds.client_secret,
        }
        resp = await client.post(
            self.token_url,
            data=payload,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": USER_AGENT,
            },
        )
        if resp.status_code != 200:
            raise AuthError(f"Token refresh failed ({resp.status_code}): {resp.text}")

        data = resp.json()
        now = time.time()
        self._creds.access_token = data["access_token"]
        if data.get("refresh_token"):
            self._creds.refresh_token = data["refresh_token"]
        self._creds.expires_at = now + float(data.get("expires_in", 900))
        if data.get("refresh_expires_in"):
            self._creds.refresh_expires_at = now + float(data["refresh_expires_in"])
        save_credentials(self._creds, self.credentials_path)
        return self._creds.access_token

    async def get_access_token(self, client: httpx.AsyncClient) -> Optional[str]:
        """Return a valid access token, refreshing proactively if near expiry."""
        if not self._creds:
            return None
        # Refresh 60 seconds before expiry
        if self._creds.access_token and time.time() < (self._creds.expires_at - 60):
            return self._creds.access_token
        if self._creds.refresh_token:
            return await self.refresh(client)
        return self._creds.access_token

    def logout(self) -> bool:
        """Remove stored credentials."""
        self._creds = None
        return delete_credentials(self.credentials_path)
