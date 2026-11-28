"""Async MangaDex API v5 client with rate limiting, retries, and OAuth2 auth."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import httpx

from mangadex_dl.auth import AuthError, AuthManager
from mangadex_dl.config import API_BASE_URL, CDN_COVERS_URL, USER_AGENT
from mangadex_dl.models import (
    AtHomeServer,
    ChapterInfo,
    CoverInfo,
    CustomListInfo,
    MangaInfo,
)
from mangadex_dl.rate_limit import AsyncRateLimiter, parse_retry_after


class MangaDexAPIError(RuntimeError):
    """Raised on non-recoverable MangaDex API errors."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"MangaDex API error ({status_code}): {message}")
        self.status_code = status_code


class MangaDexClient:
    """Async client for MangaDex API v5.

    Important: Authorization headers are ONLY sent to `api.mangadex.org`,
    never to `*.mangadex.network` CDN image nodes.
    """

    def __init__(
        self,
        auth: Optional[AuthManager] = None,
        base_url: str = API_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 4,
        api_limiter: Optional[AsyncRateLimiter] = None,
        at_home_limiter: Optional[AsyncRateLimiter] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.auth = auth or AuthManager()
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.api_limiter = api_limiter or AsyncRateLimiter(max_calls=4, period=1.0)
        # MangaDex /at-home/server has a stricter 40 req/min limit
        self.at_home_limiter = at_home_limiter or AsyncRateLimiter(max_calls=35, period=60.0)
        self._http = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
            http2=transport is None,
            transport=transport,
            headers={"User-Agent": USER_AGENT},
        )

    async def __aenter__(self) -> "MangaDexClient":
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _request_api(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Any] = None,
        require_auth: bool = False,
        is_at_home: bool = False,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        limiter = self.at_home_limiter if is_at_home else self.api_limiter
        refreshed_once = False

        for attempt in range(self.max_retries + 1):
            await limiter.acquire()

            headers: dict[str, str] = {}
            token = await self.auth.get_access_token(self._http)
            if token:
                headers["Authorization"] = f"Bearer {token}"
            elif require_auth:
                raise AuthError("Authentication required. Please run `mdx auth login` first.")

            try:
                resp = await self._http.request(method, url, params=params, headers=headers)
            except httpx.TransportError as exc:
                if attempt >= self.max_retries:
                    raise MangaDexAPIError(0, f"Network error: {exc}") from exc
                await asyncio.sleep(1.5 * (attempt + 1))
                continue

            if resp.status_code == 401 and self.auth.is_authenticated and not refreshed_once:
                refreshed_once = True
                await self.auth.refresh(self._http)
                continue

            if resp.status_code == 429:
                wait_for = parse_retry_after(resp.headers, default=5.0)
                limiter.penalize(wait_for)
                if attempt >= self.max_retries:
                    raise MangaDexAPIError(429, "Rate limit exceeded after retries.")
                await asyncio.sleep(wait_for)
                continue

            if resp.status_code >= 500:
                if attempt >= self.max_retries:
                    raise MangaDexAPIError(resp.status_code, resp.text)
                await asyncio.sleep(1.5 * (attempt + 1))
                continue

            if resp.status_code >= 400:
                raise MangaDexAPIError(resp.status_code, resp.text)

            return resp.json()

        raise MangaDexAPIError(0, "Max retries exceeded")

    async def download_bytes(self, url: str) -> bytes:
        """Download binary content from a CDN URL without sending API auth headers."""
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._http.get(url, headers={"User-Agent": USER_AGENT})
            except httpx.TransportError as exc:
                if attempt >= self.max_retries:
                    raise MangaDexAPIError(0, f"CDN network error: {exc}") from exc
                await asyncio.sleep(1.5 * (attempt + 1))
                continue

            if resp.status_code == 429:
                wait_for = parse_retry_after(resp.headers, default=3.0)
                if attempt >= self.max_retries:
                    raise MangaDexAPIError(429, f"CDN rate limited for {url}")
                await asyncio.sleep(wait_for)
                continue

            if resp.status_code >= 500:
                if attempt >= self.max_retries:
                    raise MangaDexAPIError(resp.status_code, f"CDN server error for {url}")
                await asyncio.sleep(1.5 * (attempt + 1))
                continue

            if resp.status_code >= 400:
                raise MangaDexAPIError(resp.status_code, f"CDN error for {url}: {resp.status_code}")

            return resp.content

        raise MangaDexAPIError(0, f"Failed to download {url}")

    async def get_manga(self, manga_id: str, preferred_langs: list[str] | None = None) -> MangaInfo:
        data = await self._request_api(
            "GET",
            f"/manga/{manga_id}",
            params=[("includes[]", "author"), ("includes[]", "artist"), ("includes[]", "cover_art")],
        )
        return MangaInfo.from_api(data["data"], preferred_langs=preferred_langs)

    async def search_manga(
        self,
        query: str,
        *,
        limit: int = 15,
        content_ratings: list[str] | None = None,
        preferred_langs: list[str] | None = None,
    ) -> list[MangaInfo]:
        params: list[tuple[str, str | int]] = [
            ("title", query),
            ("limit", min(limit, 100)),
            ("includes[]", "author"),
            ("includes[]", "artist"),
            ("includes[]", "cover_art"),
        ]
        for rating in content_ratings or ["safe", "suggestive", "erotica"]:
            params.append(("contentRating[]", rating))

        data = await self._request_api("GET", "/manga", params=params)
        return [MangaInfo.from_api(item, preferred_langs=preferred_langs) for item in data.get("data", [])]

    async def get_manga_feed(
        self,
        manga_id: str,
        *,
        languages: list[str] | None = None,
        content_ratings: list[str] | None = None,
    ) -> list[ChapterInfo]:
        chapters: list[ChapterInfo] = []
        offset = 0
        limit = 100

        while True:
            params: list[tuple[str, str | int]] = [
                ("limit", limit),
                ("offset", offset),
                ("order[volume]", "asc"),
                ("order[chapter]", "asc"),
                ("includes[]", "scanlation_group"),
                ("includes[]", "user"),
            ]
            for lang in languages or []:
                params.append(("translatedLanguage[]", lang))
            for rating in content_ratings or ["safe", "suggestive", "erotica", "pornographic"]:
                params.append(("contentRating[]", rating))

            data = await self._request_api("GET", f"/manga/{manga_id}/feed", params=params)
            batch = [ChapterInfo.from_api(item) for item in data.get("data", [])]
            chapters.extend(batch)

            total = data.get("total", len(chapters))
            offset += limit
            if not batch or offset >= total:
                break

        return chapters

    async def get_chapter(self, chapter_id: str) -> ChapterInfo:
        data = await self._request_api(
            "GET",
            f"/chapter/{chapter_id}",
            params=[("includes[]", "scanlation_group"), ("includes[]", "manga"), ("includes[]", "user")],
        )
        return ChapterInfo.from_api(data["data"])

    async def get_at_home_server(self, chapter_id: str, force_port_443: bool = False) -> AtHomeServer:
        params = {"forcePort443": "true"} if force_port_443 else None
        data = await self._request_api(
            "GET",
            f"/at-home/server/{chapter_id}",
            params=params,
            is_at_home=True,
        )
        ch = data["chapter"]
        return AtHomeServer(
            base_url=data["baseUrl"],
            hash=ch["hash"],
            data=ch.get("data", []),
            data_saver=ch.get("dataSaver", []),
        )

    async def get_custom_list(self, list_id: str) -> CustomListInfo:
        data = await self._request_api("GET", f"/list/{list_id}")
        return CustomListInfo.from_api(data["data"])

    async def get_manga_covers(self, manga_id: str) -> list[CoverInfo]:
        covers: list[CoverInfo] = []
        offset = 0
        limit = 100
        while True:
            data = await self._request_api(
                "GET",
                "/cover",
                params=[
                    ("manga[]", manga_id),
                    ("limit", limit),
                    ("offset", offset),
                    ("order[volume]", "asc"),
                ],
            )
            batch = [CoverInfo.from_api(item) for item in data.get("data", [])]
            covers.extend(batch)
            total = data.get("total", len(covers))
            offset += limit
            if not batch or offset >= total:
                break
        return covers

    @staticmethod
    def cover_url(manga_id: str, file_name: str, size: Optional[int] = None) -> str:
        suffix = f".{size}.jpg" if size in (256, 512) else ""
        return f"{CDN_COVERS_URL}/{manga_id}/{file_name}{suffix}"

    async def get_followed_manga(self, preferred_langs: list[str] | None = None) -> list[MangaInfo]:
        """Fetch the authenticated user's followed manga library."""
        mangas: list[MangaInfo] = []
        offset = 0
        limit = 100
        while True:
            data = await self._request_api(
                "GET",
                "/user/follows/manga",
                params=[
                    ("limit", limit),
                    ("offset", offset),
                    ("includes[]", "author"),
                    ("includes[]", "artist"),
                    ("includes[]", "cover_art"),
                ],
                require_auth=True,
            )
            batch = [MangaInfo.from_api(item, preferred_langs=preferred_langs) for item in data.get("data", [])]
            mangas.extend(batch)
            total = data.get("total", len(mangas))
            offset += limit
            if not batch or offset >= total:
                break
        return mangas
