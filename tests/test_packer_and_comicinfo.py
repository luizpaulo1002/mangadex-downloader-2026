"""Tests for ComicInfo.xml generation and CBZ/raw packing."""

import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from mangadex_dl.comicinfo import build_comicinfo_xml
from mangadex_dl.models import ChapterInfo, MangaInfo
from mangadex_dl.packer import pack_cbz, sanitize_filename, save_raw_pages


def _sample_manga() -> MangaInfo:
    return MangaInfo(
        id="m-1",
        title='Test: Manga / "Special"?',
        description="A test description.",
        year=2024,
        original_language="ja",
        authors=["Author One"],
        artists=["Artist Two"],
        tags=["Action", "Fantasy"],
    )


def _sample_chapter() -> ChapterInfo:
    return ChapterInfo(
        id="c-1",
        manga_id="m-1",
        volume="1",
        chapter="5",
        title="The Beginning",
        translated_language="pt-br",
        pages=2,
        groups=["ScanBR"],
    )


def test_sanitize_filename():
    assert sanitize_filename('Test: Manga / "Special"?') == "Test_ Manga _ _Special__"


def test_build_comicinfo_xml():
    xml_bytes = build_comicinfo_xml(_sample_manga(), _sample_chapter(), page_count=2)
    root = ET.fromstring(xml_bytes)
    assert root.tag == "ComicInfo"
    assert root.findtext("Series") == 'Test: Manga / "Special"?'
    assert root.findtext("Number") == "5"
    assert root.findtext("LanguageISO") == "pt-br"
    assert root.findtext("Manga") == "YesAndRightToLeft"
    assert root.findtext("PageCount") == "2"


def test_pack_cbz_and_raw(tmp_path: Path):
    pages = [("page1.jpg", b"img1"), ("page2.png", b"img2")]
    cbz_path = tmp_path / "out.cbz"
    pack_cbz(cbz_path, pages, _sample_manga(), _sample_chapter())

    assert cbz_path.exists()
    with zipfile.ZipFile(cbz_path, "r") as zf:
        names = zf.namelist()
        assert "ComicInfo.xml" in names
        assert "0001.jpg" in names
        assert "0002.png" in names
        assert zf.read("0001.jpg") == b"img1"

    raw_dir = tmp_path / "raw_ch"
    save_raw_pages(raw_dir, pages)
    assert (raw_dir / "0001.jpg").read_bytes() == b"img1"
    assert (raw_dir / "0002.png").read_bytes() == b"img2"
