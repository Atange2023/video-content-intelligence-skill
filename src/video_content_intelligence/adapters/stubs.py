"""Explicit adapters for platforms that have no implementation yet."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..errors import ErrorCode, PipelineError
from ..models import CapabilityStatus, Platform, VideoMetadata, VideoRef
from .base import HostPayloadCandidate


class UnsupportedPlatformAdapter:
    """Publishes unavailable platform support without fabricating any content."""

    capability_status = CapabilityStatus.NOT_IMPLEMENTED

    def __init__(self, platform: Platform) -> None:
        self.platform = platform

    def adapt(self, ref: VideoRef) -> VideoRef:
        return ref

    def extract_metadata(self, payload: Mapping[str, Any]) -> VideoMetadata:
        raise PipelineError(
            ErrorCode.UNSUPPORTED_PLATFORM,
            "Metadata extraction is not implemented for this platform.",
        )

    def extract_transcript_candidates(
        self, payload: Mapping[str, Any]
    ) -> list[HostPayloadCandidate]:
        raise PipelineError(
            ErrorCode.UNSUPPORTED_PLATFORM,
            "Transcript candidate extraction is not implemented for this platform.",
        )
