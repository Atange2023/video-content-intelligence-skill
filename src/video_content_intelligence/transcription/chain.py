"""Ordered, retry-aware acquisition of verified transcript evidence."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from ..errors import ErrorCode, PipelineError
from ..models import TranscriptArtifact, TranscriptSourceType
from .base import TranscriptProvider

_REAL_TRANSCRIPT_SOURCES = frozenset(
    {
        TranscriptSourceType.HOST_SUBTITLE,
        TranscriptSourceType.LOCAL_TRANSCRIPTION,
        TranscriptSourceType.PLATFORM_SUBTITLE,
        TranscriptSourceType.SUBTITLE_FILE,
        TranscriptSourceType.USER_TRANSCRIPT,
    }
)


class TranscriptChain:
    """Try trusted sources in priority order without fabricating transcript text."""

    def __init__(self, providers: Iterable[TranscriptProvider]) -> None:
        self._providers = tuple(providers)

    def acquire(self, context: Mapping[str, object]) -> TranscriptArtifact:
        for provider in self._providers:
            result = self._acquire_from_provider(provider, context)
            if result is not None:
                self._require_verified_source(result)
                return result
        raise PipelineError(
            ErrorCode.TRANSCRIPT_UNAVAILABLE,
            "No verified transcript source was available.",
        )

    def _acquire_from_provider(
        self, provider: TranscriptProvider, context: Mapping[str, object]
    ) -> TranscriptArtifact | None:
        for attempt in range(3):
            try:
                return provider.acquire(context)
            except PipelineError as error:
                if not error.retryable:
                    raise
                if attempt == 2:
                    return None
        return None

    @staticmethod
    def _require_verified_source(result: TranscriptArtifact) -> None:
        if result.source_type not in _REAL_TRANSCRIPT_SOURCES:
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "Transcript provider returned an unverified text source.",
            )
