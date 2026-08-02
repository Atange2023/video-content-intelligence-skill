"""End-to-end orchestration for source-backed video transcript analysis."""

from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from .adapters.douyin import DouyinAdapter
from .analysis.rules import RuleBasedAnalyzer
from .errors import ErrorCode, PipelineError
from .exporters.batch import export_batch_manifest
from .exporters.common import unique_path
from .exporters.json_exporter import export_json
from .exporters.markdown_exporter import export_markdown
from .exporters.word_exporter import export_word
from .hosts.payload import HostPayloadProvider
from .links import canonicalize_url
from .models import (
    BatchManifest,
    Platform,
    ProcessedText,
    SevenDimensionAnalysis,
    Status,
    TranscriptArtifact,
    TranscriptSourceType,
    VideoMetadata,
    VideoRef,
    VideoResult,
)
from .processing import classify_content, clean_transcript, optimize_conservatively
from .transcription import FasterWhisperProvider, TranscriptChain

PipelineInput = Mapping[str, object] | str


@dataclass(frozen=True, slots=True)
class _InvalidBatchLine:
    locator: str


_BatchPipelineInput = PipelineInput | _InvalidBatchLine
_INPUT_KEYS = frozenset({"url", "host_payload", "media_path", "transcript_text"})


class VideoPipeline:
    """Run verified inputs through deterministic processing and exporters."""

    def __init__(
        self,
        *,
        output_dir: Path | str,
        host_name: str = "local",
        transcript_chain: TranscriptChain | None = None,
        whisper_model: str = "base",
        stage_observer: Callable[[str], None] | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        self._host_payload_provider = HostPayloadProvider(host_name)
        self._transcript_chain = transcript_chain or TranscriptChain(
            [FasterWhisperProvider(whisper_model)]
        )
        self._observe = stage_observer or (lambda stage: None)
        self._analyzer = RuleBasedAnalyzer()

    def run_one(self, item: PipelineInput) -> VideoResult:
        """Process one item, returning a failed result instead of raising."""
        result, output_files = self._run_one(item, 0)
        self._observe("manifest")
        manifest_paths = (
            self.output_dir / "batch-manifest.json",
            self.output_dir / "batch-summary.md",
        )
        existed = {path: path.exists() for path in manifest_paths}
        try:
            self._write_manifest([result], output_files)
        except Exception as exc:
            self._remove_new_outputs(output_files)
            for path in manifest_paths:
                if not existed[path]:
                    path.unlink(missing_ok=True)
            return VideoResult(
                ref=result.ref,
                status=Status.FAILED,
                error=_processing_error(exc),
            )
        return result

    def run_batch(self, items: Sequence[_BatchPipelineInput]) -> BatchManifest:
        """Process every item independently while preserving original order."""
        results: list[VideoResult] = []
        output_files: list[str] = []
        for index, item in enumerate(items):
            result, item_outputs = self._run_one(item, index)
            results.append(result)
            output_files.extend(item_outputs)
        self._observe("manifest")
        return self._write_manifest(results, output_files)

    def _run_one(
        self, item: _BatchPipelineInput, index: int
    ) -> tuple[VideoResult, list[str]]:
        ref = _fallback_ref(item, index)
        try:
            self._observe("links/resolution")
            context = _validated_context(item)
            ref = _reference(context, index)
            metadata = _metadata(context)

            self._observe("transcript acquisition")
            transcript = self._acquire_transcript(context, ref)

            self._observe("cleaning")
            cleaned = clean_transcript(transcript.raw_text)
            if not cleaned.text:
                raise PipelineError(
                    ErrorCode.TRANSCRIPT_UNAVAILABLE,
                    "The verified transcript contained no analyzable spoken text.",
                )

            self._observe("classification")
            classification = classify_content(cleaned.text)

            self._observe("optimization")
            optimized = optimize_conservatively(cleaned.text)
            processed = ProcessedText(
                raw_transcript=transcript.raw_text,
                cleaned_transcript=cleaned.text,
                optimized_text=optimized.text,
                transformations=[*cleaned.transformations, *optimized.transformations],
            )

            self._observe("seven-dimensional analysis")
            source_backed_analysis = self._analyzer.analyze(cleaned.text)
            analysis = SevenDimensionAnalysis(
                dimensions=source_backed_analysis.dimensions
            )
            result = VideoResult(
                ref=ref,
                status=Status.SUCCEEDED,
                metadata=metadata,
                transcript=transcript,
                processed_text=processed,
                classification=classification,
                analysis=analysis,
            )

            self._observe("outputs")
            outputs = self._export(result)
            return result, outputs
        except PipelineError as pipeline_error:
            return VideoResult(ref=ref, status=Status.FAILED, error=pipeline_error), []
        except (TypeError, ValueError) as exc:
            validation_error = PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "The input could not be processed; check its type and local path.",
                cause=exc,
            )
            return VideoResult(
                ref=ref, status=Status.FAILED, error=validation_error
            ), []
        except Exception as exc:
            return (
                VideoResult(
                    ref=ref, status=Status.FAILED, error=_processing_error(exc)
                ),
                [],
            )

    def _acquire_transcript(
        self, context: Mapping[str, object], ref: VideoRef
    ) -> TranscriptArtifact:
        transcript_text = context.get("transcript_text")
        if transcript_text is not None:
            if not isinstance(transcript_text, str) or not transcript_text.strip():
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR,
                    "transcript_text must be a non-empty string.",
                )
            return TranscriptArtifact(
                raw_text=transcript_text,
                source_type=TranscriptSourceType.USER_TRANSCRIPT,
                source_locator="user://inline-transcript",
            )

        payload = context.get("host_payload")
        if payload is not None:
            if not isinstance(payload, Mapping):
                raise PipelineError(
                    ErrorCode.VALIDATION_ERROR, "host_payload must be an object."
                )
            if ref.platform is not Platform.DOUYIN:
                raise PipelineError(
                    ErrorCode.UNSUPPORTED_PLATFORM,
                    "No adapter is configured for this live URL platform.",
                )
            candidates = DouyinAdapter().extract_transcript_candidates(payload)
            if (
                candidates
                and payload.get("host_name") != self._host_payload_provider.host_name
            ):
                raise PipelineError(
                    ErrorCode.PROVENANCE_MISMATCH,
                    "Host payload does not match the configured host.",
                )
            for candidate in candidates:
                verified = self._host_payload_provider.load_payload(
                    {
                        "host_name": payload.get("host_name"),
                        "source_type": candidate.source_type,
                        "source_locator": candidate.source_locator,
                        "text": candidate.text,
                        "media_path": candidate.media_path,
                    }
                )
                _require_requested_video(ref, verified.source_locator)
                if verified.text is not None:
                    return TranscriptArtifact(
                        raw_text=verified.text,
                        source_type=verified.source_type,
                        source_locator=verified.source_locator,
                    )
                if verified.media_path:
                    return self._transcript_chain.acquire(
                        {"media_path": verified.media_path}
                    )

        if context.get("media_path") is not None:
            return self._transcript_chain.acquire({"media_path": context["media_path"]})
        if context.get("url") is not None:
            raise PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                (
                    "No verified transcript candidate was available. Supply a trusted "
                    "host payload with transcript_candidates, or use from-transcript "
                    "or from-media."
                ),
            )
        raise PipelineError(
            ErrorCode.VALIDATION_ERROR,
            "Provide exactly one supported input route.",
        )

    def _export(self, result: VideoResult) -> list[str]:
        name = result.ref.video_id or f"video-{result.ref.input_index + 1}"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        staging = self.output_dir / f".vci-staging-{uuid4().hex}"
        staging.mkdir()
        committed: list[Path] = []
        try:
            staged = [
                export_json(result, staging / f"{name}.json"),
                export_markdown(result, staging / f"{name}.md"),
                export_word(result, staging / f"{name}.docx"),
            ]
            for path in staged:
                target = unique_path(self.output_dir, path.stem, path.suffix)
                path.replace(target)
                committed.append(target)
            return [path.name for path in committed]
        except Exception:
            for path in committed:
                path.unlink(missing_ok=True)
            raise
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def _remove_new_outputs(self, output_files: list[str]) -> None:
        for name in output_files:
            path = self.output_dir / name
            if path.parent == self.output_dir and path.name == name:
                path.unlink(missing_ok=True)

    def _write_manifest(
        self, results: list[VideoResult], output_files: list[str]
    ) -> BatchManifest:
        manifest = BatchManifest(
            total=len(results),
            succeeded=sum(result.status is Status.SUCCEEDED for result in results),
            failed=sum(result.status is Status.FAILED for result in results),
            results=results,
            output_files=output_files,
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)
        targets = (
            self.output_dir / "batch-manifest.json",
            self.output_dir / "batch-summary.md",
        )
        originals = {
            path: path.read_bytes() if path.exists() else None for path in targets
        }
        staging = self.output_dir / f".vci-manifest-staging-{uuid4().hex}"
        staging.mkdir()
        try:
            for name in output_files:
                existing_output = self.output_dir / name
                if existing_output.is_file() and existing_output.name == name:
                    (staging / name).touch()
            export_batch_manifest(manifest, staging)
            staged = (
                staging / "batch-manifest.json",
                staging / "batch-summary.md",
            )
            for source, target in zip(staged, targets, strict=True):
                source.replace(target)
        except Exception:
            for target, original in originals.items():
                if original is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(original)
            raise
        finally:
            shutil.rmtree(staging, ignore_errors=True)
        return manifest


def _require_requested_video(ref: VideoRef, source_locator: str) -> None:
    try:
        locator_url = canonicalize_url(source_locator)
    except ValueError as exc:
        raise PipelineError(
            ErrorCode.PROVENANCE_MISMATCH,
            "Transcript source locator is not bound to the requested video.",
            cause=exc,
        ) from exc
    if locator_url == ref.canonical_url:
        return
    locator_id = _douyin_video_id(locator_url)
    if ref.video_id is not None and locator_id == ref.video_id:
        return
    raise PipelineError(
        ErrorCode.PROVENANCE_MISMATCH,
        "Transcript source locator is not bound to the requested video.",
    )


def _douyin_video_id(url: str) -> str | None:
    hostname = (urlsplit(url).hostname or "").lower().rstrip(".")
    allowed = ("douyin.com", "iesdouyin.com")
    if not any(
        hostname == suffix or hostname.endswith(f".{suffix}") for suffix in allowed
    ):
        return None
    return DouyinAdapter().extract_video_id(url)


def _processing_error(cause: Exception) -> PipelineError:
    return PipelineError(
        ErrorCode.PROCESSING_ERROR,
        "The item could not be completed because an internal processing step failed.",
        cause=cause,
    )


def _validated_context(item: _BatchPipelineInput) -> dict[str, object]:
    if isinstance(item, _InvalidBatchLine):
        raise PipelineError(
            ErrorCode.VALIDATION_ERROR, "Batch line is not a valid JSON object."
        )
    if isinstance(item, str):
        return {"url": item}
    if not isinstance(item, Mapping):
        raise PipelineError(
            ErrorCode.VALIDATION_ERROR, "Pipeline input must be a URL or object."
        )
    unknown = set(item) - _INPUT_KEYS
    if unknown:
        raise PipelineError(
            ErrorCode.VALIDATION_ERROR,
            f"Unsupported input fields: {', '.join(sorted(unknown))}.",
        )
    return dict(item)


def _reference(context: Mapping[str, object], index: int) -> VideoRef:
    value = context.get("url")
    if value is not None:
        if not isinstance(value, str):
            raise PipelineError(ErrorCode.INVALID_URL, "url must be a string.")
        try:
            canonical = canonicalize_url(value)
        except ValueError as exc:
            raise PipelineError(ErrorCode.INVALID_URL, "URL is not valid.") from exc
        platform = (
            Platform.DOUYIN
            if "douyin.com" in canonical or "iesdouyin.com" in canonical
            else Platform.UNKNOWN
        )
        return VideoRef(
            original_url=value,
            canonical_url=canonical,
            platform=platform,
            video_id=DouyinAdapter().extract_video_id(canonical)
            if platform is Platform.DOUYIN
            else None,
            input_index=index,
        )
    if context.get("media_path") is not None:
        locator = str(context["media_path"])
        return VideoRef(
            original_url=locator,
            canonical_url=f"media://{Path(locator).name}",
            platform=Platform.UNKNOWN,
            input_index=index,
        )
    return VideoRef(
        original_url="user://inline-transcript",
        canonical_url="user://inline-transcript",
        platform=Platform.UNKNOWN,
        input_index=index,
    )


def _fallback_ref(item: object, index: int) -> VideoRef:
    value = (
        item.locator
        if isinstance(item, _InvalidBatchLine)
        else item
        if isinstance(item, str)
        else "invalid://input"
    )
    return VideoRef(
        original_url=str(value),
        canonical_url=str(value),
        platform=Platform.UNKNOWN,
        input_index=index,
    )


def _metadata(context: Mapping[str, object]) -> VideoMetadata:
    payload = context.get("host_payload")
    if isinstance(payload, Mapping):
        return DouyinAdapter().extract_metadata(payload)
    return VideoMetadata()
