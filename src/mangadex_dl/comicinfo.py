"""ComicInfo.xml generator for CBZ archives."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Optional

from mangadex_dl.models import ChapterInfo, MangaInfo


def build_comicinfo_xml(
    manga: MangaInfo,
    chapter: ChapterInfo,
    page_count: Optional[int] = None,
) -> bytes:
    """Build a ComicInfo.xml byte payload compatible with Komga, Kavita, and Tachiyomi."""
    root = ET.Element("ComicInfo")
    root.set("xmlns:xsd", "http://www.w3.org/2001/XMLSchema")
    root.set("xmlns:xsi", "http://www.w3.org/2001/XMLSchema-instance")

    def add(tag: str, value: Optional[str | int]) -> None:
        if value is not None and str(value).strip() != "":
            el = ET.SubElement(root, tag)
            el.text = str(value)

    ch_title = chapter.title or (
        f"Chapter {chapter.chapter}" if chapter.chapter is not None else "Oneshot"
    )
    add("Title", ch_title)
    add("Series", manga.title)
    add("Number", chapter.chapter)
    add("Volume", chapter.volume)
    add("Summary", manga.description)
    if manga.authors:
        add("Writer", ", ".join(manga.authors))
    if manga.artists:
        add("Penciller", ", ".join(manga.artists))
    if manga.tags:
        add("Genre", ", ".join(manga.tags))
    if chapter.groups:
        add("Translator", ", ".join(chapter.groups))
    add("LanguageISO", chapter.translated_language)
    add("Year", manga.year)
    add("PageCount", page_count if page_count is not None else chapter.pages)
    add("Manga", "YesAndRightToLeft" if manga.original_language == "ja" else "Yes")
    add("Web", f"https://mangadex.org/chapter/{chapter.id}")

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
