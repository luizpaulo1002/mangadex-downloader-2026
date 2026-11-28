"""Tests for rate limit parsing and async MangaDex client + downloader."""

import zipfile
from pathlib import Path

import httpx
import respx

from mangadex_dl.auth import AuthManager
from mangadex_dl.client import MangaDexClient
from mangadex_dl.downloader import MangaDownloader
from mangadex_dl.models import FilterOptions, OutputFormat
from mangadex_dl.rate_limit import parse_retry_after


def test_parse_retry_after():
    assert parse_retry_after({"Retry-After": "12"}) == 12.0
    assert parse_retry_after({"x-ratelimit-retry-after": "3"}) == 3.0
    assert parse_retry_after({}, default=7.0) == 7.0


@respx.mock
async def test_download_manga_cbz_and_no_auth_on_cdn(tmp_path: Path):
    manga_id = "11111111-1111-1111-1111-111111111111"
    ch_id = "22222222-2222-2222-2222-222222222222"

    respx.get(f"https://api.mangadex.org/manga/{manga_id}").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "id": manga_id,
                    "attributes": {
                        "title": {"en": "Mock Manga"},
                        "description": {"en": "Mock desc"},
                        "originalLanguage": "ja",
                        "tags": [],
                    },
                    "relationships": [],
                }
            },
        )
    )

    respx.get(f"https://api.mangadex.org/manga/{manga_id}/feed").mock(
        return_value=httpx.Response(
            200,
            json={
                "total": 1,
                "data": [
                    {
                        "id": ch_id,
                        "attributes": {
                            "volume": "1",
                            "chapter": "1",
                            "title": "Start",
                            "translatedLanguage": "en",
                            "pages": 2,
                        },
                        "relationships": [],
                    }
                ],
            },
        )
    )

    respx.get(f"https://api.mangadex.org/at-home/server/{ch_id}").mock(
        return_value=httpx.Response(
            200,
            json={
                "result": "ok",
                "baseUrl": "https://node1.mangadex.network",
                "chapter": {
                    "hash": "abc123",
                    "data": ["1.jpg", "2.jpg"],
                    "dataSaver": ["1-s.jpg", "2-s.jpg"],
                },
            },
        )
    )

    cdn_route_1 = respx.get("https://node1.mangadex.network/data/abc123/1.jpg").mock(
        return_value=httpx.Response(200, content=b"PAGE1")
    )
    cdn_route_2 = respx.get("https://node1.mangadex.network/data/abc123/2.jpg").mock(
        return_value=httpx.Response(200, content=b"PAGE2")
    )

    auth = AuthManager(credentials_path=tmp_path / "creds.json")
    async with MangaDexClient(auth=auth, transport=httpx.MockTransport(respx.handler)) as client:
        dl = MangaDownloader(client=client, output_dir=tmp_path, output_format=OutputFormat.CBZ)
        stats = await dl.download_manga(manga_id, FilterOptions(languages=["en"]))

    assert stats.downloaded == 1
    assert stats.skipped == 0
    assert stats.failed == []

    # Ensure no Authorization header was sent to the CDN
    assert "authorization" not in {k.lower() for k in cdn_route_1.calls[0].request.headers.keys()}
    assert "authorization" not in {k.lower() for k in cdn_route_2.calls[0].request.headers.keys()}

    cbz_files = list((tmp_path / "Mock Manga").glob("*.cbz"))
    assert len(cbz_files) == 1
    with zipfile.ZipFile(cbz_files[0], "r") as zf:
        assert zf.read("0001.jpg") == b"PAGE1"
        assert zf.read("0002.jpg") == b"PAGE2"
        assert "ComicInfo.xml" in zf.namelist()
