"""Optional local-media transcription using faster-whisper."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..errors import ErrorCode, PipelineError
from ..models import TranscriptArtifact, TranscriptSourceType

_MEDIA_GUIDANCE = (
    "Check that FFmpeg is installed, ensure the configured model is available "
    "locally or can be downloaded over the network, or use an existing subtitle "
    "or transcript file."
)


class FasterWhisperProvider:
    """Transcribe an existing local media file without downloading media."""

    def __init__(self, model_name: str = "base") -> None:
        self._model_name = model_name

    def acquire(self, context: Mapping[str, object]) -> TranscriptArtifact | None:
        value = context.get("media_path")
        if value is None:
            return None
        if not isinstance(value, (str, Path)) or not str(value).strip():
            raise PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Media path must be a nonempty local path.",
            )
        whisper_model = self._load_model()
        path = Path(value)
        if not path.is_file():
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "The local media file does not exist.",
            )
        try:
            segments, info = whisper_model.transcribe(str(path))
            text = "\n".join(
                segment.text.strip() for segment in segments if segment.text.strip()
            ).strip()
        except PipelineError:
            raise
        except (OSError, RuntimeError) as exc:
            raise PipelineError(
                ErrorCode.DEPENDENCY_MISSING,
                f"Local media transcription could not start. {_MEDIA_GUIDANCE}",
                cause=exc,
            ) from exc
        except Exception as exc:
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                f"Local media transcription did not complete. {_MEDIA_GUIDANCE}",
                retryable=True,
                cause=exc,
            ) from exc
        if not text:
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "Local media transcription produced no spoken text.",
            )
        return TranscriptArtifact(
            raw_text=text,
            source_type=TranscriptSourceType.LOCAL_TRANSCRIPTION,
            source_locator=str(path),
            language=getattr(info, "language", None),
        )

    def _load_model(self) -> Any:
        try:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]
        except ModuleNotFoundError as exc:
            raise PipelineError(
                ErrorCode.DEPENDENCY_MISSING,
                (
                    "Install the optional 'faster-whisper' package to transcribe "
                    "local media."
                ),
                cause=exc,
            ) from exc
        try:
            return WhisperModel(self._model_name)
        except (OSError, RuntimeError) as exc:
            raise PipelineError(
                ErrorCode.DEPENDENCY_MISSING,
                f"The local transcription model could not be loaded. {_MEDIA_GUIDANCE}",
                cause=exc,
            ) from exc
