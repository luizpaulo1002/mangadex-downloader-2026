"""Tests for MangaDex URL and UUID parsing."""

import pytest

from mangadex_dl.models import TargetType
from mangadex_dl.url_parser import parse_target

SAMPLE_UUID = "a96676e5-8ae2-425e-b549-7f15dd34a6d8"


def test_parse_raw_uuid():
    res = parse_target(SAMPLE_UUID)
    assert res.target_type == TargetType.MANGA
    assert res.target_id == SAMPLE_UUID


@pytest.mark.parametrize(
    ("url", "expected_type"),
    [
        (f"https://mangadex.org/title/{SAMPLE_UUID}/frieren", TargetType.MANGA),
        (f"https://mangadex.org/manga/{SAMPLE_UUID}", TargetType.MANGA),
        (f"https://mangadex.org/chapter/{SAMPLE_UUID}", TargetType.CHAPTER),
        (f"https://mangadex.org/list/{SAMPLE_UUID}/my-list", TargetType.LIST),
        (f"https://mangadex.org/covers/{SAMPLE_UUID}", TargetType.COVER),
    ],
)
def test_parse_urls(url: str, expected_type: TargetType):
    res = parse_target(url)
    assert res.target_type == expected_type
    assert res.target_id == SAMPLE_UUID


def test_parse_invalid_url_raises():
    with pytest.raises(ValueError):
        parse_target("https://mangadex.org/not-a-valid-target")
