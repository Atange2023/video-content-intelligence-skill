"""Validated loading of structured payloads returned by a trusted host."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..errors import ErrorCode, PipelineError
from ..models import TranscriptArtifact, TranscriptSourceType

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
class HostPayload:
    host_name: str
    source_type: TranscriptSourceType
    source_locator: str
    text: str | None = None
    media_path: str | None = None


class HostPayloadProvider:
    """Accepts local JSON fixtures or files supplied by one named host."""

    def __init__(self, host_name: str) -> None:
        self.host_name = host_name

    def load(self, payload: str | Path | Mapping[str, Any]) -> TranscriptArtifact:
        loaded = self.load_payload(payload)
        if loaded.text is None:
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "Host payload did not include transcript text.",
            )
        return TranscriptArtifact(
            raw_text=loaded.text,
            source_type=loaded.source_type,
            source_locator=loaded.source_locator,
        )

    def load_payload(self, payload: str | Path | Mapping[str, Any]) -> HostPayload:
        data = self._decode(payload)
        host_name = data.get("host_name")
        if not isinstance(host_name, str) or host_name != self.host_name:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Host payload provenance does not match the configured host.",
            )
        source_locator = data.get("source_locator")
        if not isinstance(source_locator, str) or not source_locator.strip():
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Host payload must include a source locator.",
            )
        text = data.get("text")
        media_path = data.get("media_path")
        if text is not None:
            if not isinstance(text, str) or not text.strip():
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "Host payload text is invalid.",
                )
        if media_path is not None:
            if not isinstance(media_path, str) or not media_path.strip():
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "Host payload media path is invalid.",
                )
        if text is None and media_path is None:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Host payload must include text or a media path.",
            )
        try:
            source_type = TranscriptSourceType(data["source_type"])
        except (KeyError, ValueError, TypeError) as exc:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Host payload source type is invalid.",
                cause=exc,
            ) from exc
        if source_type not in _REAL_TRANSCRIPT_SOURCES:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Host payload source is not a verified transcript source.",
            )
        return HostPayload(
            host_name=host_name,
            source_type=source_type,
            source_locator=source_locator,
            text=text,
            media_path=media_path,
        )

    def _decode(self, payload: str | Path | Mapping[str, Any]) -> Mapping[str, Any]:
        if isinstance(payload, Mapping):
            return payload
        try:
            if isinstance(payload, Path):
                raw = payload.read_text(encoding="utf-8")
            else:
                raw = payload
            data = json.loads(raw)
        except (OSError, TypeError, json.JSONDecodeError) as exc:
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Host payload is not valid JSON.",
                cause=exc,
            ) from exc
        if not isinstance(data, Mapping):
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Host payload must be an object.",
            )
        return data
