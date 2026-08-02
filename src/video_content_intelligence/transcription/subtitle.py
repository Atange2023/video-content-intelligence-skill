"""Local subtitle-file provider; it never reads page metadata as a transcript."""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path

from ..errors import ErrorCode, PipelineError
from ..models import TranscriptArtifact, TranscriptSourceType

_TIMESTAMP_LINE = re.compile(
    r"^\s*(?:\d{1,2}:)?\d{2}:\d{2}[,.]\d{3}\s*-->\s*"
    r"(?:\d{1,2}:)?\d{2}:\d{2}[,.]\d{3}(?:\s+.*)?$"
)
_SEQUENCE_LINE = re.compile(r"^\s*\d+\s*$")


class SubtitleFileProvider:
    """Parse a user-supplied local SRT, VTT, or plain-text subtitle file."""

    _SUPPORTED_SUFFIXES = frozenset({".srt", ".txt", ".vtt"})

    def acquire(self, context: Mapping[str, object]) -> TranscriptArtifact | None:
        value = context.get("subtitle_path")
        if value is None:
            return None
        if not isinstance(value, (str, Path)) or not str(value).strip():
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Subtitle path must be a nonempty local path.",
            )
        path = Path(value)
        if path.suffix.lower() not in self._SUPPORTED_SUFFIXES:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Subtitle file must use the .srt, .vtt, or .txt extension.",
            )
        if not path.is_file():
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "The user-provided subtitle file does not exist.",
            )
        try:
            raw_text = path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "The user-provided subtitle file could not be read.",
                cause=exc,
            ) from exc
        spoken_text = self._extract_spoken_text(raw_text)
        if not spoken_text:
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "The user-provided subtitle file contains no spoken text.",
            )
        return TranscriptArtifact(
            raw_text=spoken_text,
            source_type=TranscriptSourceType.SUBTITLE_FILE,
            source_locator=str(path),
        )

    @staticmethod
    def _extract_spoken_text(raw_text: str) -> str:
        lines: list[str] = []
        for line in raw_text.splitlines():
            candidate = line.strip()
            if not candidate or candidate.upper() == "WEBVTT":
                continue
            if _TIMESTAMP_LINE.match(candidate) or _SEQUENCE_LINE.match(candidate):
                continue
            lines.append(candidate)
        return "\n".join(lines).strip()
