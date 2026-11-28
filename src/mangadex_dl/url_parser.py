"""Parse MangaDex URLs and raw UUIDs into structured targets."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from mangadex_dl.models import ParsedTarget, TargetType

UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
PATH_UUID_RE = re.compile(
    r"/(title|manga|chapter|list|covers)/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)


def parse_target(value: str, default_type: TargetType = TargetType.MANGA) -> ParsedTarget:
    """Parse a MangaDex URL or raw UUID into a ParsedTarget.

    Supports:
    - https://mangadex.org/title/<uuid>/slug
    - https://mangadex.org/manga/<uuid>/slug
    - https://mangadex.org/chapter/<uuid>
    - https://mangadex.org/list/<uuid>/slug
    - https://mangadex.org/covers/<uuid>
    - Raw UUID (defaults to `default_type`)
    """
    cleaned = value.strip()
    if UUID_RE.match(cleaned):
        return ParsedTarget(target_type=default_type, target_id=cleaned.lower())

    parsed = urlparse(cleaned)
    match = PATH_UUID_RE.search(parsed.path)
    if not match:
        raise ValueError(f"Could not extract MangaDex target type and UUID from: {value}")

    kind, target_id = match.group(1).lower(), match.group(2).lower()
    mapping = {
        "title": TargetType.MANGA,
        "manga": TargetType.MANGA,
        "chapter": TargetType.CHAPTER,
        "list": TargetType.LIST,
        "covers": TargetType.COVER,
    }
    return ParsedTarget(target_type=mapping[kind], target_id=target_id)
