"""Pydantic data models for MangaDex API v5 entities and download options."""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class OutputFormat(str, Enum):
    RAW = "raw"
    CBZ = "cbz"


class TargetType(str, Enum):
    MANGA = "manga"
    CHAPTER = "chapter"
    LIST = "list"
    COVER = "cover"


class ParsedTarget(BaseModel):
    target_type: TargetType
    target_id: str


class LocalizedText(BaseModel):
    values: dict[str, str] = Field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: Optional[dict[str, str]]) -> "LocalizedText":
        return cls(values=raw or {})

    def pick(self, preferred: list[str] | None = None, fallback: str = "") -> str:
        if not self.values:
            return fallback
        for lang in preferred or ["en", "ja-ro", "ja", "pt-br", "pt"]:
            if lang in self.values and self.values[lang]:
                return self.values[lang]
        return next((v for v in self.values.values() if v), fallback)


class MangaInfo(BaseModel):
    id: str
    title: str
    alt_titles: list[str] = Field(default_factory=list)
    description: str = ""
    status: Optional[str] = None
    year: Optional[int] = None
    content_rating: Optional[str] = None
    original_language: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    authors: list[str] = Field(default_factory=list)
    artists: list[str] = Field(default_factory=list)
    cover_filename: Optional[str] = None

    @classmethod
    def from_api(cls, item: dict[str, Any], preferred_langs: list[str] | None = None) -> "MangaInfo":
        attrs = item.get("attributes", {})
        titles = LocalizedText.from_raw(attrs.get("title"))
        title = titles.pick(preferred_langs, fallback=item.get("id", "Unknown"))

        alt_titles: list[str] = []
        for entry in attrs.get("altTitles") or []:
            if isinstance(entry, dict):
                alt_titles.extend(v for v in entry.values() if v)

        desc = LocalizedText.from_raw(attrs.get("description")).pick(preferred_langs, fallback="")

        tags: list[str] = []
        for tag in attrs.get("tags") or []:
            tag_name = LocalizedText.from_raw(tag.get("attributes", {}).get("name")).pick(["en"])
            if tag_name:
                tags.append(tag_name)

        authors: list[str] = []
        artists: list[str] = []
        cover_filename: Optional[str] = None
        for rel in item.get("relationships") or []:
            rel_type = rel.get("type")
            rel_attrs = rel.get("attributes") or {}
            if rel_type == "author" and rel_attrs.get("name"):
                authors.append(rel_attrs["name"])
            elif rel_type == "artist" and rel_attrs.get("name"):
                artists.append(rel_attrs["name"])
            elif rel_type == "cover_art" and rel_attrs.get("fileName"):
                cover_filename = rel_attrs["fileName"]

        return cls(
            id=item["id"],
            title=title,
            alt_titles=alt_titles,
            description=desc,
            status=attrs.get("status"),
            year=attrs.get("year"),
            content_rating=attrs.get("contentRating"),
            original_language=attrs.get("originalLanguage"),
            tags=tags,
            authors=authors,
            artists=artists,
            cover_filename=cover_filename,
        )


class ChapterInfo(BaseModel):
    id: str
    manga_id: Optional[str] = None
    volume: Optional[str] = None
    chapter: Optional[str] = None
    title: Optional[str] = None
    translated_language: str = "en"
    pages: int = 0
    external_url: Optional[str] = None
    publish_at: Optional[str] = None
    groups: list[str] = Field(default_factory=list)
    group_ids: list[str] = Field(default_factory=list)
    uploader_id: Optional[str] = None

    @property
    def is_oneshot(self) -> bool:
        return self.chapter is None and (self.title or "").lower() == "oneshot"

    @property
    def chapter_float(self) -> Optional[float]:
        if self.chapter is None:
            return None
        try:
            return float(self.chapter)
        except ValueError:
            return None

    @classmethod
    def from_api(cls, item: dict[str, Any]) -> "ChapterInfo":
        attrs = item.get("attributes", {})
        manga_id: Optional[str] = None
        groups: list[str] = []
        group_ids: list[str] = []
        uploader_id: Optional[str] = None

        for rel in item.get("relationships") or []:
            rel_type = rel.get("type")
            rel_attrs = rel.get("attributes") or {}
            if rel_type == "manga":
                manga_id = rel.get("id")
            elif rel_type == "scanlation_group":
                group_ids.append(rel["id"])
                if rel_attrs.get("name"):
                    groups.append(rel_attrs["name"])
            elif rel_type == "user":
                uploader_id = rel.get("id")

        return cls(
            id=item["id"],
            manga_id=manga_id,
            volume=attrs.get("volume"),
            chapter=attrs.get("chapter"),
            title=attrs.get("title"),
            translated_language=attrs.get("translatedLanguage") or "en",
            pages=attrs.get("pages") or 0,
            external_url=attrs.get("externalUrl"),
            publish_at=attrs.get("publishAt"),
            groups=groups,
            group_ids=group_ids,
            uploader_id=uploader_id,
        )


class AtHomeServer(BaseModel):
    base_url: str
    hash: str
    data: list[str] = Field(default_factory=list)
    data_saver: list[str] = Field(default_factory=list)

    def page_urls(self, data_saver: bool = False) -> list[tuple[str, str]]:
        """Return list of (filename, full_url) pairs."""
        quality = "data-saver" if data_saver else "data"
        files = self.data_saver if data_saver else self.data
        base = self.base_url.rstrip("/")
        return [(fname, f"{base}/{quality}/{self.hash}/{fname}") for fname in files]


class CoverInfo(BaseModel):
    id: str
    manga_id: Optional[str] = None
    volume: Optional[str] = None
    file_name: str
    description: Optional[str] = None

    @classmethod
    def from_api(cls, item: dict[str, Any]) -> "CoverInfo":
        attrs = item.get("attributes", {})
        manga_id = None
        for rel in item.get("relationships") or []:
            if rel.get("type") == "manga":
                manga_id = rel.get("id")
                break
        return cls(
            id=item["id"],
            manga_id=manga_id,
            volume=attrs.get("volume"),
            file_name=attrs.get("fileName", ""),
            description=attrs.get("description"),
        )


class CustomListInfo(BaseModel):
    id: str
    name: str
    manga_ids: list[str] = Field(default_factory=list)

    @classmethod
    def from_api(cls, item: dict[str, Any]) -> "CustomListInfo":
        attrs = item.get("attributes", {})
        manga_ids = [
            rel["id"]
            for rel in (item.get("relationships") or [])
            if rel.get("type") == "manga" and rel.get("id")
        ]
        return cls(
            id=item["id"],
            name=attrs.get("name", item["id"]),
            manga_ids=manga_ids,
        )


class FilterOptions(BaseModel):
    languages: list[str] = Field(default_factory=lambda: ["en"])
    groups: list[str] = Field(default_factory=list)
    exclude_groups: list[str] = Field(default_factory=list)
    chapter_start: Optional[float] = None
    chapter_end: Optional[float] = None
    volumes: list[str] = Field(default_factory=list)
    no_oneshot: bool = False
    deduplicate: bool = True
    content_ratings: list[str] = Field(
        default_factory=lambda: ["safe", "suggestive", "erotica", "pornographic"]
    )
