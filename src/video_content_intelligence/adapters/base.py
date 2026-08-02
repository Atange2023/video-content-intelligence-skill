"""Shared platform-adapter protocol and structured host candidates."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from ..errors import ErrorCode, PipelineError
from ..models import (
    CapabilityStatus,
    TranscriptSourceType,
    VideoMetadata,
    VideoRef,
)

_REAL_TRANSCRIPT_SOURCES = frozenset(
    {
        TranscriptSourceType.HOST_SUBTITLE,
        TranscriptSourceType.LOCAL_TRANSCRIPTION,
        TranscriptSourceType.PLATFORM_SUBTITLE,
        TranscriptSourceType.SUBTITLE_FILE,
        TranscriptSourceType.USER_TRANSCRIPT,
    }
)


@dataclass(frozen=True)
class HostPayloadCandidate:
    """A validated, host-returned transcript candidate; never a page scrape."""

    source_type: TranscriptSourceType
    source_locator: str
    text: str | None = None
    media_path: str | None = None

    def __post_init__(self) -> None:
        if self.source_type not in _REAL_TRANSCRIPT_SOURCES:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Transcript candidate source is not a verified transcript source.",
            )
        if not self.source_locator.strip():
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Transcript candidate must include a source locator.",
            )
        if self.text is None and self.media_path is None:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Transcript candidate must include text or a media path.",
            )


@runtime_checkable
class PlatformAdapter(Protocol):
    """Normalizes explicit platform fixtures without fetching platform content."""

    capability_status: CapabilityStatus

    def adapt(self, ref: VideoRef) -> VideoRef: ...

    def extract_metadata(self, payload: Mapping[str, Any]) -> VideoMetadata: ...

    def extract_transcript_candidates(
        self, payload: Mapping[str, Any]
    ) -> list[HostPayloadCandidate]: ...
