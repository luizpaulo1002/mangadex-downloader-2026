"""Output formatting, filename sanitization, and CBZ / raw image packing."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Sequence

from mangadex_dl.comicinfo import build_comicinfo_xml
from mangadex_dl.models import ChapterInfo, MangaInfo, OutputFormat

INVALID_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(name: str, max_length: int = 120) -> str:
    """Sanitize a string for safe use as a file or directory name on Windows/POSIX."""
    cleaned = INVALID_CHARS_RE.sub("_", name).strip(" .")
    if not cleaned:
        cleaned = "untitled"
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip(" .")
    return cleaned


def format_chapter_name(chapter: ChapterInfo) -> str:
    """Build a human-readable, sortable chapter stem."""
    parts: list[str] = []
    if chapter.volume:
        parts.append(f"Vol.{chapter.volume}")
    if chapter.chapter is not None:
        # Pad integer part to 4 digits for clean lexicographical sorting
        raw = chapter.chapter
        if "." in raw:
            whole, frac = raw.split(".", 1)
            padded = f"{whole.zfill(4)}.{frac}" if whole.isdigit() else raw
        else:
            padded = raw.zfill(4) if raw.isdigit() else raw
        parts.append(f"Ch.{padded}")
    elif chapter.is_oneshot:
        parts.append("Oneshot")
    else:
        parts.append(f"Ch.{chapter.id[:8]}")

    if chapter.title:
        parts.append(sanitize_filename(chapter.title, max_length=60))

    if chapter.groups:
        parts.append(f"[{sanitize_filename(chapter.groups[0], max_length=30)}]")

    return sanitize_filename(" - ".join(parts), max_length=150)


def get_chapter_output_path(
    base_dir: Path,
    manga: MangaInfo,
    chapter: ChapterInfo,
    output_format: OutputFormat,
) -> Path:
    """Return the destination folder (RAW) or .cbz file path (CBZ)."""
    manga_dir = base_dir / sanitize_filename(manga.title)
    stem = format_chapter_name(chapter)
    if output_format == OutputFormat.CBZ:
        return manga_dir / f"{stem}.cbz"
    return manga_dir / stem


def pack_cbz(
    dest_cbz: Path,
    pages: Sequence[tuple[str, bytes]],
    manga: MangaInfo,
    chapter: ChapterInfo,
) -> Path:
    """Write pages and ComicInfo.xml into a CBZ archive atomically."""
    dest_cbz.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_cbz.with_suffix(".cbz.tmp")

    comicinfo = build_comicinfo_xml(manga, chapter, page_count=len(pages))
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("ComicInfo.xml", comicinfo)
        for idx, (orig_name, content) in enumerate(pages, start=1):
            ext = Path(orig_name).suffix or ".jpg"
            arcname = f"{idx:04d}{ext}"
            zf.writestr(arcname, content)

    tmp_path.replace(dest_cbz)
    return dest_cbz


def save_raw_pages(
    dest_dir: Path,
    pages: Sequence[tuple[str, bytes]],
) -> Path:
    """Write pages into a chapter directory atomically per page."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    for idx, (orig_name, content) in enumerate(pages, start=1):
        ext = Path(orig_name).suffix or ".jpg"
        target = dest_dir / f"{idx:04d}{ext}"
        tmp = target.with_suffix(f"{ext}.tmp")
        tmp.write_bytes(content)
        tmp.replace(target)
    return dest_dir


def _extract_cbz_metadata(cbz_path: Path) -> tuple[str | None, float, bytes | None]:
    """Return (volume, chapter_sort_num, raw_comicinfo_bytes) from a chapter CBZ."""
    vol: str | None = None
    ch_num: float = float("inf")
    comicinfo_bytes: bytes | None = None

    try:
        with zipfile.ZipFile(cbz_path, "r") as zf:
            if "ComicInfo.xml" in zf.namelist():
                import xml.etree.ElementTree as ET

                comicinfo_bytes = zf.read("ComicInfo.xml")
                root = ET.fromstring(comicinfo_bytes)
                vol_text = root.findtext("Volume")
                if vol_text and vol_text.strip():
                    vol = vol_text.strip()
                num_text = root.findtext("Number")
                if num_text and num_text.strip():
                    try:
                        ch_num = float(num_text.strip())
                    except ValueError:
                        pass
    except zipfile.BadZipFile:
        pass

    if vol is None:
        m_vol = re.search(r"Vol\.([^\s-]+)", cbz_path.stem)
        if m_vol:
            vol = m_vol.group(1)

    if ch_num == float("inf"):
        m_ch = re.search(r"Ch\.([0-9]+(?:\.[0-9]+)?)", cbz_path.stem)
        if m_ch:
            ch_num = float(m_ch.group(1))

    return vol, ch_num, comicinfo_bytes


def _volume_sort_key(vol: str) -> tuple[int, float, str]:
    if vol == "No Volume":
        return (2, float("inf"), vol)
    try:
        return (0, float(vol), vol)
    except ValueError:
        return (1, float("inf"), vol)


def _format_volume_label(vol: str) -> str:
    if vol == "No Volume":
        return "No Volume"
    if vol.isdigit():
        return f"Vol.{vol.zfill(2)}"
    return f"Vol.{vol}"


def merge_cbz_by_volume(
    manga_dir: Path,
    output_dir: Path | None = None,
    *,
    delete_chapters: bool = False,
) -> list[Path]:
    """Merge chapter CBZ files in `manga_dir` into one CBZ per volume."""
    import xml.etree.ElementTree as ET

    if not manga_dir.is_dir():
        raise FileNotFoundError(f"Directory not found: {manga_dir}")

    dest_root = output_dir or (manga_dir / "Volumes")
    dest_root.mkdir(parents=True, exist_ok=True)

    cbz_files = sorted(p for p in manga_dir.iterdir() if p.is_file() and p.suffix.lower() == ".cbz")
    if not cbz_files:
        return []

    grouped: dict[str, list[tuple[float, Path, bytes | None]]] = {}
    for cbz in cbz_files:
        vol, ch_num, comicinfo_bytes = _extract_cbz_metadata(cbz)
        key = vol or "No Volume"
        grouped.setdefault(key, []).append((ch_num, cbz, comicinfo_bytes))

    created: list[Path] = []
    manga_name = sanitize_filename(manga_dir.name)

    for vol in sorted(grouped.keys(), key=_volume_sort_key):
        entries = sorted(grouped[vol], key=lambda item: (item[0], item[1].name))
        vol_label = _format_volume_label(vol)
        out_cbz = dest_root / sanitize_filename(f"{manga_name} - {vol_label}.cbz", max_length=150)
        tmp_cbz = out_cbz.with_suffix(".cbz.tmp")

        page_idx = 0
        base_comicinfo = next((item[2] for item in entries if item[2] is not None), None)

        with zipfile.ZipFile(tmp_cbz, "w", compression=zipfile.ZIP_STORED) as out_zf:
            for _, ch_cbz, _ in entries:
                with zipfile.ZipFile(ch_cbz, "r") as in_zf:
                    img_names = sorted(
                        n for n in in_zf.namelist()
                        if not n.endswith("/") and Path(n).name.lower() != "comicinfo.xml"
                    )
                    for name in img_names:
                        page_idx += 1
                        ext = Path(name).suffix or ".jpg"
                        out_zf.writestr(f"{page_idx:05d}{ext}", in_zf.read(name))

            if base_comicinfo is not None:
                root = ET.fromstring(base_comicinfo)
                for tag_name in ("Number", "Web"):
                    el = root.find(tag_name)
                    if el is not None:
                        root.remove(el)
                title_el = root.find("Title")
                if title_el is None:
                    title_el = ET.SubElement(root, "Title")
                title_el.text = vol_label
                pc_el = root.find("PageCount")
                if pc_el is None:
                    pc_el = ET.SubElement(root, "PageCount")
                pc_el.text = str(page_idx)
                ET.indent(root, space="  ")
                out_zf.writestr("ComicInfo.xml", ET.tostring(root, encoding="utf-8", xml_declaration=True))

        tmp_cbz.replace(out_cbz)
        created.append(out_cbz)

        if delete_chapters:
            for _, ch_cbz, _ in entries:
                ch_cbz.unlink(missing_ok=True)

    return created
