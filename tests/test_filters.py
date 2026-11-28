"""Tests for chapter filtering, deduplication, and sorting."""

from mangadex_dl.filters import filter_chapters
from mangadex_dl.models import ChapterInfo, FilterOptions


def _ch(
    cid: str,
    chapter: str | None,
    lang: str = "en",
    pages: int = 10,
    groups: list[str] | None = None,
    volume: str | None = "1",
    title: str | None = None,
    external_url: str | None = None,
) -> ChapterInfo:
    return ChapterInfo(
        id=cid,
        chapter=chapter,
        translated_language=lang,
        pages=pages,
        groups=groups or ["GroupA"],
        volume=volume,
        title=title,
        external_url=external_url,
    )


def test_filter_languages_and_range():
    chapters = [
        _ch("1", "1", "en"),
        _ch("2", "2", "pt-br"),
        _ch("3", "3", "en"),
        _ch("4", "10", "en"),
        _ch("5", "11", "es"),
    ]
    opts = FilterOptions(languages=["en", "pt-br"], chapter_start=2, chapter_end=10)
    res = filter_chapters(chapters, opts)
    assert [c.id for c in res] == ["2", "3", "4"]


def test_filter_skips_external_and_deduplicates():
    chapters = [
        _ch("ext", "1", "en", pages=0, external_url="https://example.com"),
        _ch("low", "2", "en", pages=12, groups=["GroupA"]),
        _ch("high", "2", "en", pages=20, groups=["GroupB"]),
        _ch("excl", "3", "en", pages=15, groups=["BadGroup"]),
    ]
    opts = FilterOptions(languages=["en"], exclude_groups=["BadGroup"], deduplicate=True)
    res = filter_chapters(chapters, opts)
    assert [c.id for c in res] == ["high"]


def test_filter_no_oneshot():
    chapters = [
        _ch("os", None, "en", title="Oneshot"),
        _ch("ch1", "1", "en"),
    ]
    res = filter_chapters(chapters, FilterOptions(languages=["en"], no_oneshot=True))
    assert [c.id for c in res] == ["ch1"]
