"""Shared validation and filename helpers for output exporters."""

from __future__ import annotations

import re
from pathlib import Path

from video_content_intelligence.models import Status, VideoResult

_INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_WINDOWS_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}


def require_succeeded(result: VideoResult) -> None:
    """Reject successful-document exports for a failed or incomplete result."""
    if result.status is not Status.SUCCEEDED:
        raise ValueError(
            "Only succeeded VideoResult values can receive success documents."
        )
    if any(
        value is None
        for value in (
            result.metadata,
            result.transcript,
            result.processed_text,
            result.classification,
            result.analysis,
        )
    ):
        raise ValueError("Succeeded VideoResult is missing required export content.")


def safe_filename(value: str, *, default: str = "untitled") -> str:
    """Return a Windows-safe flat filename while preserving a valid extension."""
    cleaned = _INVALID_FILENAME.sub("", value).strip().rstrip(". ")
    if not cleaned:
        return default
    stem = cleaned.split(".", 1)[0].upper()
    if stem in _RESERVED_WINDOWS_NAMES:
        return default
    return cleaned


def unique_path(directory: Path, name: str, suffix: str) -> Path:
    """Return the first non-existent deterministic filename in *directory*."""
    directory.mkdir(parents=True, exist_ok=True)
    base = safe_filename(name)
    target = directory / f"{base}{suffix}"
    index = 2
    while target.exists():
        target = directory / f"{base} ({index}){suffix}"
        index += 1
    return target


def output_path(path: Path | str) -> Path:
    """Preserve the caller parent while sanitizing and uniquifying only its name."""
    requested = Path(path)
    suffix = _INVALID_FILENAME.sub("", requested.suffix)
    return unique_path(requested.parent, requested.stem, suffix)


def result_title(result: VideoResult) -> str:
    """Use the source title, with canonical URL as a truthful fallback."""
    assert result.metadata is not None
    return result.metadata.title or result.ref.canonical_url


def route_disclosure(result: VideoResult) -> str:
    """Describe exactly where the transcript came from."""
    assert result.transcript is not None
    return (
        f"{result.transcript.source_type.value} via {result.transcript.source_locator}"
    )
