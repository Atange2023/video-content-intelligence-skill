from __future__ import annotations

from pathlib import Path

import pytest

from video_content_intelligence.errors import ErrorCode, PipelineError
from video_content_intelligence.models import TranscriptArtifact, TranscriptSourceType
from video_content_intelligence.transcription.chain import TranscriptChain
from video_content_intelligence.transcription.faster_whisper import (
    FasterWhisperProvider,
)
from video_content_intelligence.transcription.subtitle import SubtitleFileProvider


def context(**overrides: object) -> dict[str, object]:
    return {"subtitle_path": None, "media_path": None, **overrides}


class CountingProvider:
    def __init__(self, name: str, result: TranscriptArtifact | None = None) -> None:
        self.name = name
        self.result = result
        self.calls = 0

    def acquire(self, acquisition_context: object) -> TranscriptArtifact | None:
        self.calls += 1
        return self.result


class RaisingProvider(CountingProvider):
    def __init__(self, error: PipelineError) -> None:
        super().__init__("raising")
        self.error = error

    def acquire(self, acquisition_context: object) -> TranscriptArtifact | None:
        self.calls += 1
        raise self.error


def artifact(text: str = "Verified transcript.") -> TranscriptArtifact:
    return TranscriptArtifact(
        raw_text=text,
        source_type=TranscriptSourceType.SUBTITLE_FILE,
        source_locator="fixture://subtitle",
    )


def test_chain_returns_first_successful_provider_result() -> None:
    first = CountingProvider("first", artifact("First verified transcript."))
    second = CountingProvider("second", artifact("Second verified transcript."))

    result = TranscriptChain([first, second]).acquire(context())

    assert result.raw_text == "First verified transcript."
    assert first.calls == 1
    assert second.calls == 0


def test_subtitle_provider_removes_srt_timestamps_and_sequence_lines() -> None:
    fixture = Path(__file__).parent / "fixtures" / "sample.srt"

    result = SubtitleFileProvider().acquire(context(subtitle_path=fixture))

    assert result is not None
    assert result.raw_text == "First spoken line.\nSecond spoken line."
    assert result.source_type is TranscriptSourceType.SUBTITLE_FILE
    assert result.source_locator == str(fixture)
    assert result.content_hash


def test_subtitle_provider_rejects_blank_spoken_text() -> None:
    subtitle = Path(__file__).parent / "fixtures" / "blank.vtt"

    with pytest.raises(PipelineError) as exc:
        SubtitleFileProvider().acquire(context(subtitle_path=subtitle))

    assert exc.value.code is ErrorCode.TRANSCRIPT_UNAVAILABLE


def test_chain_uses_audio_provider_after_subtitle_provider_has_no_result() -> None:
    subtitles = CountingProvider("subtitles")
    audio = CountingProvider("audio", artifact("Audio-derived transcript."))

    result = TranscriptChain([subtitles, audio]).acquire(context())

    assert result.raw_text == "Audio-derived transcript."
    assert subtitles.calls == 1
    assert audio.calls == 1


def test_faster_whisper_reports_missing_optional_dependency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import builtins

    original_import = builtins.__import__

    def missing_faster_whisper(name: str, *args: object, **kwargs: object) -> object:
        if name == "faster_whisper":
            raise ModuleNotFoundError(name=name)
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", missing_faster_whisper)

    with pytest.raises(PipelineError) as exc:
        FasterWhisperProvider().acquire(context(media_path="C:/fixtures/clip.mp4"))

    assert exc.value.code is ErrorCode.DEPENDENCY_MISSING
    assert "faster-whisper" in exc.value.message


def test_chain_preserves_permanent_provider_error_without_retrying() -> None:
    permanent = RaisingProvider(
        PipelineError(ErrorCode.AUTH_REQUIRED, "Authentication is required.")
    )
    fallback = CountingProvider("fallback", artifact())

    with pytest.raises(PipelineError) as exc:
        TranscriptChain([permanent, fallback]).acquire(context())

    assert exc.value is permanent.error
    assert permanent.calls == 1
    assert fallback.calls == 0


def test_chain_retries_transient_provider_exactly_three_total_attempts() -> None:
    transient = RaisingProvider(
        PipelineError(ErrorCode.NETWORK_TIMEOUT, "Timed out.", retryable=True)
    )

    with pytest.raises(PipelineError) as exc:
        TranscriptChain([transient]).acquire(context())

    assert exc.value.code is ErrorCode.TRANSCRIPT_UNAVAILABLE
    assert transient.calls == 3


def test_all_sources_fail_without_fabricating_text() -> None:
    empty = CountingProvider("empty")
    missing_media = CountingProvider("missing-media")

    with pytest.raises(PipelineError) as exc:
        TranscriptChain([empty, missing_media]).acquire(context())

    assert exc.value.code is ErrorCode.TRANSCRIPT_UNAVAILABLE


def test_chain_rejects_page_description_returned_by_a_provider() -> None:
    unverified = CountingProvider(
        "page-description",
        TranscriptArtifact(
            raw_text="This page description is not a transcript.",
            source_type=TranscriptSourceType.PAGE_DESCRIPTION,
            source_locator="fixture://page/description",
        ),
    )

    with pytest.raises(PipelineError) as exc:
        TranscriptChain([unverified]).acquire(context())

    assert exc.value.code is ErrorCode.TRANSCRIPT_UNAVAILABLE
    assert unverified.calls == 1


def test_subtitle_provider_removes_short_vtt_timestamps() -> None:
    fixture = Path(__file__).parent / "fixtures" / "short_timestamp.vtt"

    result = SubtitleFileProvider().acquire(context(subtitle_path=fixture))

    assert result is not None
    assert result.raw_text == "Short-format spoken line."
