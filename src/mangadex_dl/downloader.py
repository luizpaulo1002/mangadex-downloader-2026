"""Async concurrent chapter & cover downloader with resume and progress display."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from mangadex_dl.client import MangaDexAPIError, MangaDexClient
from mangadex_dl.filters import filter_chapters
from mangadex_dl.models import (
    ChapterInfo,
    FilterOptions,
    MangaInfo,
    OutputFormat,
    TargetType,
)
from mangadex_dl.packer import (
    get_chapter_output_path,
    pack_cbz,
    sanitize_filename,
    save_raw_pages,
)
from mangadex_dl.url_parser import parse_target


class DownloadStats:
    def __init__(self) -> None:
        self.downloaded: int = 0
        self.skipped: int = 0
        self.failed: list[str] = []


class MangaDownloader:
    """Coordinates fetching metadata, filtering, and downloading chapters/covers."""

    def __init__(
        self,
        client: MangaDexClient,
        output_dir: Path,
        output_format: OutputFormat = OutputFormat.CBZ,
        data_saver: bool = False,
        max_concurrent_chapters: int = 2,
        max_concurrent_pages: int = 4,
        force_port_443: bool = False,
        console: Optional[Console] = None,
    ) -> None:
        self.client = client
        self.output_dir = output_dir
        self.output_format = output_format
        self.data_saver = data_saver
        self.chapter_sem = asyncio.Semaphore(max(1, max_concurrent_chapters))
        self.page_sem = asyncio.Semaphore(max(1, max_concurrent_pages))
        self.force_port_443 = force_port_443
        self.console = console or Console()

    def _is_chapter_complete(self, dest: Path, expected_pages: int) -> bool:
        if self.output_format == OutputFormat.CBZ:
            return dest.is_file() and dest.stat().st_size > 0
        if not dest.is_dir():
            return False
        files = [f for f in dest.iterdir() if f.is_file() and not f.name.endswith(".tmp")]
        return len(files) >= expected_pages and expected_pages > 0

    async def _download_page(self, url: str) -> bytes:
        async with self.page_sem:
            return await self.client.download_bytes(url)

    async def _download_chapter_pages(
        self,
        chapter: ChapterInfo,
        progress: Progress,
        task_id: int,
    ) -> list[tuple[str, bytes]]:
        at_home = await self.client.get_at_home_server(
            chapter.id, force_port_443=self.force_port_443
        )
        page_entries = at_home.page_urls(data_saver=self.data_saver)
        if not page_entries:
            raise MangaDexAPIError(0, f"Chapter {chapter.id} returned 0 pages.")

        progress.update(task_id, total=len(page_entries), completed=0)

        async def fetch_one(idx: int, fname: str, url: str) -> tuple[int, str, bytes]:
            try:
                data = await self._download_page(url)
            except MangaDexAPIError as exc:
                # 403 on MangaDex@Home indicates expired baseUrl (>15 min); refresh once
                if exc.status_code == 403:
                    fresh = await self.client.get_at_home_server(
                        chapter.id, force_port_443=self.force_port_443
                    )
                    fresh_entries = fresh.page_urls(data_saver=self.data_saver)
                    if idx < len(fresh_entries):
                        data = await self._download_page(fresh_entries[idx][1])
                    else:
                        raise
                else:
                    raise
            progress.advance(task_id, 1)
            return idx, fname, data

        results = await asyncio.gather(
            *(fetch_one(i, fname, url) for i, (fname, url) in enumerate(page_entries))
        )
        results.sort(key=lambda r: r[0])
        return [(fname, data) for _, fname, data in results]

    async def download_chapter(
        self,
        manga: MangaInfo,
        chapter: ChapterInfo,
        progress: Progress,
        stats: DownloadStats,
    ) -> None:
        dest = get_chapter_output_path(self.output_dir, manga, chapter, self.output_format)
        if self._is_chapter_complete(dest, chapter.pages):
            stats.skipped += 1
            return

        label = f"Ch.{chapter.chapter or chapter.id[:6]}"
        async with self.chapter_sem:
            task_id = progress.add_task(f"[cyan]{label}", total=max(1, chapter.pages))
            try:
                pages = await self._download_chapter_pages(chapter, progress, task_id)
                if self.output_format == OutputFormat.CBZ:
                    pack_cbz(dest, pages, manga, chapter)
                else:
                    save_raw_pages(dest, pages)
                stats.downloaded += 1
            except Exception as exc:
                stats.failed.append(f"{label} ({chapter.id}): {exc}")
                progress.console.print(f"[red]Failed {label}: {exc}[/red]")
            finally:
                progress.remove_task(task_id)

    async def download_manga(
        self,
        manga_id: str,
        filters: FilterOptions,
        *,
        include_covers: bool = False,
    ) -> DownloadStats:
        manga = await self.client.get_manga(manga_id, preferred_langs=filters.languages)
        self.console.print(f"[bold green]Manga:[/bold green] {manga.title} ({manga.id})")

        raw_chapters = await self.client.get_manga_feed(
            manga_id,
            languages=filters.languages,
            content_ratings=filters.content_ratings,
        )
        chapters = filter_chapters(raw_chapters, filters)
        self.console.print(
            f"Found [bold]{len(chapters)}[/bold] chapters after filtering "
            f"(from {len(raw_chapters)} total)."
        )

        stats = DownloadStats()
        if include_covers:
            await self.download_covers(manga)

        if not chapters:
            return stats

        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            console=self.console,
        ) as progress:
            await asyncio.gather(
                *(self.download_chapter(manga, ch, progress, stats) for ch in chapters)
            )

        return stats

    async def download_single_chapter(
        self,
        chapter_id: str,
        preferred_langs: list[str] | None = None,
    ) -> DownloadStats:
        chapter = await self.client.get_chapter(chapter_id)
        if chapter.manga_id:
            manga = await self.client.get_manga(chapter.manga_id, preferred_langs=preferred_langs)
        else:
            manga = MangaInfo(id="unknown", title="Unknown Manga")

        stats = DownloadStats()
        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            console=self.console,
        ) as progress:
            await self.download_chapter(manga, chapter, progress, stats)
        return stats

    async def download_covers(self, manga: MangaInfo) -> int:
        covers = await self.client.get_manga_covers(manga.id)
        covers_dir = self.output_dir / sanitize_filename(manga.title) / "Covers"
        covers_dir.mkdir(parents=True, exist_ok=True)
        saved = 0
        for cover in covers:
            vol = f"Vol.{cover.volume}" if cover.volume else cover.id[:8]
            ext = Path(cover.file_name).suffix or ".jpg"
            dest = covers_dir / sanitize_filename(f"{vol}{ext}")
            if dest.exists() and dest.stat().st_size > 0:
                continue
            url = self.client.cover_url(manga.id, cover.file_name)
            data = await self._download_page(url)
            dest.write_bytes(data)
            saved += 1
        self.console.print(f"Saved [bold]{saved}[/bold] cover(s) to {covers_dir}")
        return saved

    async def download_target(
        self,
        target: str,
        filters: FilterOptions,
        *,
        include_covers: bool = False,
    ) -> DownloadStats:
        parsed = parse_target(target)
        if parsed.target_type == TargetType.MANGA:
            return await self.download_manga(parsed.target_id, filters, include_covers=include_covers)
        if parsed.target_type == TargetType.CHAPTER:
            return await self.download_single_chapter(parsed.target_id, preferred_langs=filters.languages)
        if parsed.target_type == TargetType.COVER:
            manga = await self.client.get_manga(parsed.target_id, preferred_langs=filters.languages)
            await self.download_covers(manga)
            return DownloadStats()
        if parsed.target_type == TargetType.LIST:
            custom_list = await self.client.get_custom_list(parsed.target_id)
            self.console.print(
                f"[bold magenta]List:[/bold magenta] {custom_list.name} "
                f"({len(custom_list.manga_ids)} titles)"
            )
            combined = DownloadStats()
            for mid in custom_list.manga_ids:
                sub = await self.download_manga(mid, filters, include_covers=include_covers)
                combined.downloaded += sub.downloaded
                combined.skipped += sub.skipped
                combined.failed.extend(sub.failed)
            return combined
        raise ValueError(f"Unsupported target type: {parsed.target_type}")
