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
