"""Douyin fixture normalization adapter."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

from ..errors import ErrorCode, PipelineError
from ..models import (
    CapabilityStatus,
    Platform,
    TranscriptSourceType,
    VideoMetadata,
    VideoRef,
)
from .base import HostPayloadCandidate


class DouyinAdapter:
    """Normalizes explicit resolved URLs and host-returned fixture payloads only."""

    capability_status = CapabilityStatus.AVAILABLE

    def adapt(self, ref: VideoRef) -> VideoRef:
        if ref.platform is not Platform.DOUYIN:
            raise PipelineError(
                ErrorCode.UNSUPPORTED_PLATFORM,
                "The Douyin adapter only accepts Douyin references.",
            )
        video_id = self.extract_video_id(ref.canonical_url)
        return ref.model_copy(update={"video_id": video_id})

    def extract_video_id(self, url: str) -> str | None:
        path_parts = [part for part in urlsplit(url).path.split("/") if part]
        try:
            return path_parts[path_parts.index("video") + 1]
        except (ValueError, IndexError):
            return None

    def extract_metadata(self, payload: Mapping[str, Any]) -> VideoMetadata:
        """Map only explicitly supplied fixture fields; no page fetch is attempted."""
        tags = payload.get("tags", [])
        return VideoMetadata(
            title=_optional_string(payload.get("title")),
            author=_optional_string(payload.get("author")),
            description=_optional_string(payload.get("description")),
            tags=[tag for tag in tags if isinstance(tag, str)]
            if isinstance(tags, list)
            else [],
            duration_seconds=_optional_duration(payload.get("duration_seconds")),
        )

    def extract_transcript_candidates(
        self, payload: Mapping[str, Any]
    ) -> list[HostPayloadCandidate]:
        """Validate only explicit structured candidates supplied by the host."""
        raw_candidates = payload.get("transcript_candidates", [])
        if raw_candidates == []:
            return []
        if not isinstance(raw_candidates, list):
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Transcript candidates must be a list.",
            )
        candidates: list[HostPayloadCandidate] = []
        for raw_candidate in raw_candidates:
            if not isinstance(raw_candidate, Mapping):
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "Transcript candidate must be an object.",
                )
            try:
                source_type = TranscriptSourceType(raw_candidate["source_type"])
                source_locator = raw_candidate["source_locator"]
            except (KeyError, TypeError, ValueError) as exc:
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "Transcript candidate source is invalid.",
                    cause=exc,
                ) from exc
            text = raw_candidate.get("text")
            media_path = raw_candidate.get("media_path")
            if not isinstance(source_locator, str):
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "Transcript candidate source locator is invalid.",
                )
            if text is not None and not isinstance(text, str):
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "Transcript candidate text is invalid.",
                )
            if media_path is not None and not isinstance(media_path, str):
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "Transcript candidate media path is invalid.",
                )
            candidates.append(
                HostPayloadCandidate(
                    source_type=source_type,
                    source_locator=source_locator,
                    text=text,
                    media_path=media_path,
                )
            )
        return candidates


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _optional_duration(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value >= 0 else None
