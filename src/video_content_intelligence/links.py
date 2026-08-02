"""Offline extraction and normalization for supported video links."""

from __future__ import annotations

import re
from collections.abc import Sequence
from urllib.parse import SplitResult, urlsplit, urlunsplit

from .models import Platform, VideoRef

_DOUYIN_URL_RE = re.compile(
    r"https?://(?:[A-Za-z0-9-]+\.)*(?:v\.douyin\.com|douyin\.com|iesdouyin\.com)(?::\d+)?(?=$|[/?#\s<>\uFF0C\u3002\uFF01\uFF1F\uFF1B\uFF1A\u3001\uFF09])(?:[/?#][^\s<>\uFF0C\u3002\uFF01\uFF1F\uFF1B\uFF1A\u3001\uFF09]*)?",
    re.IGNORECASE,
)
_TRAILING_PUNCTUATION = (
    ".,!?;:\uff0c\u3002\uff01\uff1f\uff1b\uff1a\u3001)]}\u3011\u300b\u3009\uff09\"'"
)


def canonicalize_url(url: str) -> str:
    """Normalize an HTTP(S) URL while preserving its path and query string."""
    cleaned = url.strip().rstrip(_TRAILING_PUNCTUATION)
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("URL scheme must be HTTP or HTTPS")
    if not parsed.hostname:
        raise ValueError("URL must include a host")
    return urlunsplit(_normalized_parts(parsed))


def extract_video_refs(text: str) -> list[VideoRef]:
    """Extract supported Douyin URLs from text without performing network access."""
    refs: list[VideoRef] = []
    for input_index, match in enumerate(_DOUYIN_URL_RE.finditer(text)):
        original_url = match.group(0)
        try:
            canonical_url = canonicalize_url(original_url)
        except ValueError:
            continue
        refs.append(
            VideoRef(
                original_url=original_url,
                canonical_url=canonical_url,
                platform=_platform_from_url(canonical_url),
                video_id=_video_id_from_url(canonical_url),
                input_index=input_index,
            )
        )
    return refs


def deduplicate_refs(refs: Sequence[VideoRef]) -> list[VideoRef]:
    """Keep first-seen videos, preferring platform video IDs over URLs."""
    seen_video_ids: set[tuple[Platform, str]] = set()
    seen_urls: set[str] = set()
    unique_refs: list[VideoRef] = []
    for ref in refs:
        video_key = (ref.platform, ref.video_id) if ref.video_id else None
        if ref.canonical_url in seen_urls or (
            video_key is not None and video_key in seen_video_ids
        ):
            continue
        seen_urls.add(ref.canonical_url)
        if video_key is not None:
            seen_video_ids.add(video_key)
        unique_refs.append(ref)
    return unique_refs


def _normalized_parts(parsed: SplitResult) -> SplitResult:
    host = parsed.hostname.lower() if parsed.hostname else ""
    netloc = host
    if parsed.port is not None:
        netloc = f"{host}:{parsed.port}"
    return SplitResult(parsed.scheme.lower(), netloc, parsed.path, parsed.query, "")


def _platform_from_url(url: str) -> Platform:
    hostname = urlsplit(url).hostname or ""
    if hostname == "douyin.com" or hostname.endswith(".douyin.com"):
        return Platform.DOUYIN
    if hostname == "iesdouyin.com" or hostname.endswith(".iesdouyin.com"):
        return Platform.DOUYIN
    return Platform.UNKNOWN


def _video_id_from_url(url: str) -> str | None:
    parsed = urlsplit(url)
    hostname = parsed.hostname or ""
    if hostname == "douyin.com" or hostname.endswith(".douyin.com"):
        match = re.search(r"/video/([^/?#]+)", parsed.path)
        return match.group(1) if match else None
    if hostname == "iesdouyin.com" or hostname.endswith(".iesdouyin.com"):
        match = re.search(r"/(?:share/)?video/([^/?#]+)", parsed.path)
        return match.group(1) if match else None
    return None
