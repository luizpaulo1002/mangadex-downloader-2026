"""Chapter filtering, sorting, and deduplication logic."""

from __future__ import annotations

from mangadex_dl.models import ChapterInfo, FilterOptions


def _chapter_sort_key(ch: ChapterInfo) -> tuple[int, float, str]:
    num = ch.chapter_float
    if num is None:
        return (1, float("inf"), ch.title or ch.id)
    return (0, num, ch.id)


def filter_chapters(chapters: list[ChapterInfo], opts: FilterOptions) -> list[ChapterInfo]:
    """Filter, deduplicate, and sort chapters according to FilterOptions."""
    lang_set = {lang.lower() for lang in opts.languages} if opts.languages else set()
    include_groups = {g.lower() for g in opts.groups}
    exclude_groups = {g.lower() for g in opts.exclude_groups}
    volume_set = {v.lower() for v in opts.volumes}

    filtered: list[ChapterInfo] = []
    for ch in chapters:
        # Skip external-only chapters with no hosted pages
        if ch.external_url and ch.pages == 0:
            continue
        if ch.pages <= 0:
            continue

        if lang_set and ch.translated_language.lower() not in lang_set:
            continue

        if opts.no_oneshot and ch.is_oneshot:
            continue

        if volume_set:
            vol = (ch.volume or "").lower()
            if vol not in volume_set:
                continue

        ch_groups_lower = {g.lower() for g in ch.groups} | {gid.lower() for gid in ch.group_ids}
        if include_groups and not (ch_groups_lower & include_groups):
            continue
        if exclude_groups and (ch_groups_lower & exclude_groups):
            continue

        num = ch.chapter_float
        if opts.chapter_start is not None:
            if num is None or num < opts.chapter_start:
                continue
        if opts.chapter_end is not None:
            if num is None or num > opts.chapter_end:
                continue

        filtered.append(ch)

    if opts.deduplicate:
        lang_priority = {lang.lower(): idx for idx, lang in enumerate(opts.languages)}
        best_by_key: dict[tuple[str, str], ChapterInfo] = {}
        for ch in filtered:
            key = (ch.translated_language.lower(), ch.chapter if ch.chapter is not None else f"id:{ch.id}")
            existing = best_by_key.get(key)
            if existing is None:
                best_by_key[key] = ch
                continue
            # Prefer more pages, then earlier publish date
            if ch.pages > existing.pages:
                best_by_key[key] = ch
            elif ch.pages == existing.pages and (ch.publish_at or "") < (existing.publish_at or ""):
                best_by_key[key] = ch

        # If multiple languages were requested and deduplicating across languages isn't desired,
        # we already keyed by (language, chapter). Sort by chapter then language priority.
        result = sorted(
            best_by_key.values(),
            key=lambda c: (_chapter_sort_key(c), lang_priority.get(c.translated_language.lower(), 999)),
        )
        return result

    return sorted(filtered, key=_chapter_sort_key)
