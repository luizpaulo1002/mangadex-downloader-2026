"""Typer + Rich CLI for mangadex-dl."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import httpx
import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from mangadex_dl import __version__
from mangadex_dl.auth import AuthError, AuthManager
from mangadex_dl.client import MangaDexAPIError, MangaDexClient
from mangadex_dl.config import USER_AGENT, load_config
from mangadex_dl.downloader import MangaDownloader
from mangadex_dl.filters import filter_chapters
from mangadex_dl.models import FilterOptions, OutputFormat
from mangadex_dl.packer import merge_cbz_by_volume
from mangadex_dl.url_parser import parse_target

app = typer.Typer(
    name="mdx",
    help="Modern async MangaDex downloader CLI (CBZ/ComicInfo.xml, OAuth2 Personal Client, smart rate limiting).",
    no_args_is_help=True,
)
auth_app = typer.Typer(help="Manage MangaDex OAuth2 Personal Client authentication.")
app.add_typer(auth_app, name="auth")

console = Console()


def _parse_csv(values: list[str] | None) -> list[str]:
    result: list[str] = []
    for v in values or []:
        for part in v.split(","):
            cleaned = part.strip()
            if cleaned:
                result.append(cleaned)
    return result


@app.command()
def version() -> None:
    """Show mangadex-dl version."""
    console.print(f"mangadex-dl [bold cyan]{__version__}[/bold cyan]")


@app.command()
def download(
    targets: list[str] = typer.Argument(..., help="MangaDex URL(s) or UUID(s) (manga, chapter, list, or cover)."),
    output: Optional[Path] = typer.Option(None, "-o", "--output", help="Output directory."),
    fmt: Optional[OutputFormat] = typer.Option(None, "-f", "--format", help="Output format: cbz or raw."),
    lang: Optional[list[str]] = typer.Option(None, "-l", "--lang", help="Translated language code(s), e.g. en, pt-br."),
    group: Optional[list[str]] = typer.Option(None, "-g", "--group", help="Include only these scanlation group(s)."),
    exclude_group: Optional[list[str]] = typer.Option(None, "--exclude-group", help="Exclude these scanlation group(s)."),
    volume: Optional[list[str]] = typer.Option(None, "-v", "--volume", help="Filter by volume number(s)."),
    start: Optional[float] = typer.Option(None, "--start", help="Start chapter number (inclusive)."),
    end: Optional[float] = typer.Option(None, "--end", help="End chapter number (inclusive)."),
    data_saver: Optional[bool] = typer.Option(None, "--data-saver/--no-data-saver", help="Use compressed data-saver images."),
    no_oneshot: bool = typer.Option(False, "--no-oneshot", help="Skip oneshot chapters."),
    no_dedup: bool = typer.Option(False, "--no-dedup", help="Keep duplicate chapter numbers from different groups."),
    covers: bool = typer.Option(False, "--covers", help="Also download all volume covers."),
    chapters_concurrency: Optional[int] = typer.Option(None, "--chapters-concurrency", min=1, max=8, help="Concurrent chapters."),
    pages_concurrency: Optional[int] = typer.Option(None, "--pages-concurrency", min=1, max=16, help="Concurrent pages per chapter."),
    force_port_443: bool = typer.Option(False, "--force-port-443", help="Force MangaDex@Home nodes on port 443."),
) -> None:
    """Download manga, chapters, covers, or custom lists from MangaDex."""
    cfg = load_config()
    out_dir = output or Path(cfg.output_dir)
    out_fmt = fmt or OutputFormat(cfg.default_format)
    langs = _resolve_langs(lang, cfg.default_languages)
    use_data_saver = cfg.data_saver if data_saver is None else data_saver

    filters = FilterOptions(
        languages=langs,
        groups=_parse_csv(group),
        exclude_groups=_parse_csv(exclude_group),
        volumes=_parse_csv(volume),
        chapter_start=start,
        chapter_end=end,
        no_oneshot=no_oneshot,
        deduplicate=not no_dedup,
    )

    async def _run() -> None:
        async with MangaDexClient() as client:
            dl = MangaDownloader(
                client=client,
                output_dir=out_dir,
                output_format=out_fmt,
                data_saver=use_data_saver,
                max_concurrent_chapters=chapters_concurrency or cfg.max_concurrent_chapters,
                max_concurrent_pages=pages_concurrency or cfg.max_concurrent_pages,
                force_port_443=force_port_443,
                console=console,
            )
            total_dl = 0
            total_skip = 0
            all_failed: list[str] = []
            for target in targets:
                stats = await dl.download_target(target, filters, include_covers=covers)
                total_dl += stats.downloaded
                total_skip += stats.skipped
                all_failed.extend(stats.failed)

            console.print(
                f"\n[bold green]Done![/bold green] Downloaded: [bold]{total_dl}[/bold], "
                f"Skipped (existing): [bold]{total_skip}[/bold], "
                f"Failed: [bold red]{len(all_failed)}[/bold red]"
            )
            if all_failed:
                for item in all_failed:
                    console.print(f"  [red]- {item}[/red]")
                raise typer.Exit(code=1)

    try:
        asyncio.run(_run())
    except (MangaDexAPIError, AuthError, ValueError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1)


@app.command()
def search(
    query: str = typer.Argument(..., help="Manga title to search."),
    limit: int = typer.Option(10, "-n", "--limit", min=1, max=50, help="Max results to display."),
    lang: Optional[list[str]] = typer.Option(None, "-l", "--lang", help="Preferred language(s) for titles/download."),
    download_choice: bool = typer.Option(True, "--interactive/--no-interactive", help="Prompt to download a result."),
) -> None:
    """Search MangaDex titles and optionally download one."""
    cfg = load_config()
    langs = _resolve_langs(lang, cfg.default_languages)

    async def _run() -> None:
        async with MangaDexClient() as client:
            results = await client.search_manga(query, limit=limit, preferred_langs=langs)
            if not results:
                console.print("[yellow]No manga found.[/yellow]")
                return

            table = Table(title=f"Search results for: {query}")
            table.add_column("#", style="cyan", justify="right")
            table.add_column("Title", style="bold")
            table.add_column("Year", justify="right")
            table.add_column("Status")
            table.add_column("ID", style="dim")

            for idx, m in enumerate(results, start=1):
                table.add_row(str(idx), m.title, str(m.year or "-"), m.status or "-", m.id)

            console.print(table)

            if not download_choice:
                return

            choice = Prompt.ask(
                "Enter # to download (or press Enter to exit)",
                default="",
            ).strip()
            if not choice:
                return
            if not choice.isdigit() or not (1 <= int(choice) <= len(results)):
                console.print("[red]Invalid selection.[/red]")
                raise typer.Exit(code=1)

            selected = results[int(choice) - 1]
            dl = MangaDownloader(
                client=client,
                output_dir=Path(cfg.output_dir),
                output_format=OutputFormat(cfg.default_format),
                data_saver=cfg.data_saver,
                console=console,
            )
            stats = await dl.download_manga(selected.id, FilterOptions(languages=langs))
            console.print(
                f"[bold green]Done![/bold green] Downloaded: {stats.downloaded}, "
                f"Skipped: {stats.skipped}, Failed: {len(stats.failed)}"
            )

    try:
        asyncio.run(_run())
    except MangaDexAPIError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1)


@app.command()
def info(
    target: str = typer.Argument(..., help="MangaDex manga URL or UUID."),
    lang: Optional[list[str]] = typer.Option(None, "-l", "--lang", help="Language filter for chapter count."),
) -> None:
    """Display manga metadata and available chapter count."""
    cfg = load_config()
    langs = _resolve_langs(lang, cfg.default_languages)
    parsed = parse_target(target)

    async def _run() -> None:
        async with MangaDexClient() as client:
            manga = await client.get_manga(parsed.target_id, preferred_langs=langs)
            feed = await client.get_manga_feed(manga.id, languages=langs)
            filtered = filter_chapters(feed, FilterOptions(languages=langs))

            lang_display = ", ".join(langs) if langs else "all"

            latest_line = "-"
            if filtered:
                numbered = [c for c in filtered if c.chapter_float is not None]
                latest = numbered[-1] if numbered else filtered[-1]
                ch_label = f"Ch.{latest.chapter}" if latest.chapter is not None else (latest.title or latest.id[:8])
                title_part = f" - {latest.title}" if latest.title and latest.chapter is not None else ""
                lang_part = f" [{latest.translated_language}]" if not langs else ""
                group_part = f" [{latest.groups[0]}]" if latest.groups else ""
                date_part = f" ({latest.publish_at[:10]})" if latest.publish_at else ""
                latest_line = f"[bold green]{ch_label}[/bold green]{title_part}{lang_part}{group_part}{date_part}"

            recent_line = "-"
            dated = [c for c in feed if c.publish_at]
            if dated:
                recent = max(dated, key=lambda c: c.publish_at or "")
                ch_label = f"Ch.{recent.chapter}" if recent.chapter is not None else (recent.title or recent.id[:8])
                lang_part = f" [{recent.translated_language}]" if not langs else ""
                group_part = f" [{recent.groups[0]}]" if recent.groups else ""
                recent_line = f"{ch_label}{lang_part}{group_part} ({recent.publish_at[:10]})"

            body = (
                f"[bold]{manga.title}[/bold]\n"
                f"ID: [dim]{manga.id}[/dim]\n"
                f"Authors: {', '.join(manga.authors) or '-'}\n"
                f"Status: {manga.status or '-'} | Year: {manga.year or '-'} | Rating: {manga.content_rating or '-'}\n"
                f"Tags: {', '.join(manga.tags[:8]) or '-'}\n"
                f"Chapters ({lang_display}): [bold cyan]{len(filtered)}[/bold cyan] unique "
                f"({len(feed)} total entries)\n"
                f"Latest chapter: {latest_line}\n"
                f"Latest upload: {recent_line}\n\n"
                f"{manga.description[:400]}"
            )
            console.print(Panel(body, title="Manga Info", expand=False))

    try:
        asyncio.run(_run())
    except (MangaDexAPIError, ValueError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1)


@auth_app.command("login")
def auth_login(
    username: str = typer.Option(..., prompt=True, help="MangaDex username."),
    password: str = typer.Option(..., prompt=True, hide_input=True, help="MangaDex password."),
    client_id: str = typer.Option(..., prompt="Personal Client ID", help="MangaDex Personal Client ID."),
    client_secret: str = typer.Option(..., prompt="Personal Client Secret", hide_input=True, help="MangaDex Personal Client Secret."),
) -> None:
    """Authenticate with MangaDex OAuth2 Personal Client."""
    manager = AuthManager()

    async def _run() -> None:
        async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}) as http:
            creds = await manager.login(http, username, password, client_id, client_secret)
            console.print(f"[bold green]Logged in as {creds.username}![/bold green]")

    try:
        asyncio.run(_run())
    except AuthError as exc:
        console.print(f"[bold red]Auth Error:[/bold red] {exc}")
        raise typer.Exit(code=1)


@auth_app.command("status")
def auth_status() -> None:
    """Check current authentication status."""
    manager = AuthManager()
    if manager.is_authenticated and manager.credentials:
        console.print(
            f"[green]Authenticated[/green] as [bold]{manager.credentials.username}[/bold] "
            f"(client_id: [dim]{manager.credentials.client_id}[/dim])"
        )
    else:
        console.print("[yellow]Not authenticated.[/yellow] Run `mdx auth login` to sign in.")


@auth_app.command("logout")
def auth_logout() -> None:
    """Remove saved MangaDex credentials."""
    manager = AuthManager()
    if manager.logout():
        console.print("[green]Logged out and removed saved credentials.[/green]")
    else:
        console.print("[yellow]No saved credentials found.[/yellow]")


@app.command()
def library(
    download_all: bool = typer.Option(False, "--download", help="Download all followed manga."),
    lang: Optional[list[str]] = typer.Option(None, "-l", "--lang", help="Translated language code(s)."),
) -> None:
    """List (and optionally download) manga from your MangaDex followed library."""
    cfg = load_config()
    langs = _resolve_langs(lang, cfg.default_languages)

    async def _run() -> None:
        async with MangaDexClient() as client:
            mangas = await client.get_followed_manga(preferred_langs=langs)
            if not mangas:
                console.print("[yellow]Your followed library is empty.[/yellow]")
                return

            table = Table(title=f"Followed Manga ({len(mangas)})")
            table.add_column("#", style="cyan", justify="right")
            table.add_column("Title", style="bold")
            table.add_column("Status")
            table.add_column("ID", style="dim")
            for idx, m in enumerate(mangas, start=1):
                table.add_row(str(idx), m.title, m.status or "-", m.id)
            console.print(table)

            if download_all:
                dl = MangaDownloader(
                    client=client,
                    output_dir=Path(cfg.output_dir),
                    output_format=OutputFormat(cfg.default_format),
                    data_saver=cfg.data_saver,
                    console=console,
                )
                filters = FilterOptions(languages=langs)
                for m in mangas:
                    await dl.download_manga(m.id, filters)

    try:
        asyncio.run(_run())
    except (MangaDexAPIError, AuthError) as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1)


@app.command("merge-volumes")
def merge_volumes(
    manga_dir: Path = typer.Argument(..., help="Path to the manga folder containing chapter .cbz files."),
    output: Optional[Path] = typer.Option(None, "-o", "--output", help="Output folder for merged volume .cbz files (default: <manga_dir>/Volumes)."),
    delete_chapters: bool = typer.Option(False, "--delete-chapters", help="Delete individual chapter .cbz files after merging."),
) -> None:
    """Merge individual chapter .cbz files into one .cbz per volume."""
    try:
        created = merge_cbz_by_volume(
            manga_dir=manga_dir,
            output_dir=output,
            delete_chapters=delete_chapters,
        )
    except FileNotFoundError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1)

    if not created:
        console.print(f"[yellow]No .cbz files found in {manga_dir}[/yellow]")
        return

    console.print(f"[bold green]Merged {len(created)} volume(s):[/bold green]")
    for vol_path in created:
        console.print(f"  [cyan]- {vol_path}[/cyan]")


if __name__ == "__main__":
    app()
