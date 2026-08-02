from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from video_content_intelligence.config import load_config
from video_content_intelligence.errors import ErrorCode, PipelineError
from video_content_intelligence.models import (
    Status,
    TranscriptArtifact,
)
from video_content_intelligence.pipeline import VideoPipeline
from video_content_intelligence.transcription.chain import TranscriptChain


class RaisingProvider:
    def __init__(self, error: Exception) -> None:
        self.error = error
        self.calls = 0

    def acquire(self, context: object) -> TranscriptArtifact | None:
        self.calls += 1
        raise self.error


def test_run_one_executes_the_fixed_stage_order_and_writes_all_outputs(
    tmp_path: Path,
) -> None:
    stages: list[str] = []
    pipeline = VideoPipeline(output_dir=tmp_path, stage_observer=stages.append)

    result = pipeline.run_one(
        {"transcript_text": "第一，三个方法。研究数据证明有效。关注我。#学习"}
    )

    assert result.status is Status.SUCCEEDED
    assert stages == [
        "links/resolution",
        "transcript acquisition",
        "cleaning",
        "classification",
        "optimization",
        "seven-dimensional analysis",
        "outputs",
        "manifest",
    ]
    assert len(list(tmp_path.glob("*.json"))) == 2
    assert len(list(tmp_path.glob("*.md"))) == 2
    assert len(list(tmp_path.glob("*.docx"))) == 1
    report_path = next(
        path for path in tmp_path.glob("video-*.md") if path.name != "batch-summary.md"
    )
    report_text = report_path.read_text(encoding="utf-8")
    assert (
        "\u7f3a\u5c11\u8be5\u7ef4\u5ea6\u7684\u76f4\u63a5\u8bb2\u7a3f\u8bc1\u636e\u3002"
        in report_text
    )
    manifest = json.loads((tmp_path / "batch-manifest.json").read_text("utf-8"))
    assert (manifest["total"], manifest["succeeded"], manifest["failed"]) == (1, 1, 0)


def test_batch_isolates_failures_preserves_order_and_never_exports_failed_docs(
    tmp_path: Path,
) -> None:
    pipeline = VideoPipeline(output_dir=tmp_path)

    manifest = pipeline.run_batch(
        [
            {"transcript_text": "第一个有效转录。"},
            {"unexpected": "must be rejected"},
            {"transcript_text": "第三个有效转录。"},
        ]
    )

    assert [result.ref.input_index for result in manifest.results] == [0, 1, 2]
    assert [result.status for result in manifest.results] == [
        Status.SUCCEEDED,
        Status.FAILED,
        Status.SUCCEEDED,
    ]
    assert (manifest.total, manifest.succeeded, manifest.failed) == (3, 2, 1)
    assert manifest.results[1].error.code is ErrorCode.VALIDATION_ERROR
    assert len(list(tmp_path.glob("*.docx"))) == 2


def test_model_runtime_error_is_actionable_and_does_not_stop_third_batch_item(
    tmp_path: Path, monkeypatch: object
) -> None:
    class BrokenModel:
        def __init__(self, model_name: str) -> None:
            raise RuntimeError("private model stack detail")

    monkeypatch.setitem(
        sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=BrokenModel)
    )
    pipeline = VideoPipeline(output_dir=tmp_path)

    manifest = pipeline.run_batch(
        [
            {"transcript_text": "first verified transcript"},
            {"media_path": str(tmp_path / "clip.mp4")},
            {"transcript_text": "third item must still be processed"},
        ]
    )

    assert [result.status for result in manifest.results] == [
        Status.SUCCEEDED,
        Status.FAILED,
        Status.SUCCEEDED,
    ]
    error = manifest.results[1].error
    assert error.code is ErrorCode.DEPENDENCY_MISSING
    assert "FFmpeg" in error.message
    assert "subtitle" in error.message.lower()
    assert "private model stack detail" not in error.message


def test_unexpected_item_exception_becomes_processing_error_and_batch_continues(
    tmp_path: Path,
) -> None:
    provider = RaisingProvider(RuntimeError("private unexpected detail"))
    pipeline = VideoPipeline(
        output_dir=tmp_path, transcript_chain=TranscriptChain([provider])
    )

    manifest = pipeline.run_batch(
        [
            {"media_path": "fixture.mp4"},
            {"transcript_text": "later item must still be processed"},
        ]
    )

    assert [result.status for result in manifest.results] == [
        Status.FAILED,
        Status.SUCCEEDED,
    ]
    assert manifest.results[0].error.code is ErrorCode.PROCESSING_ERROR
    assert "private unexpected detail" not in manifest.results[0].error.message


def test_word_export_failure_leaves_no_partial_success_documents(
    tmp_path: Path, monkeypatch: object
) -> None:
    def fail_word(result: object, path: object) -> None:
        raise RuntimeError("word backend failed")

    monkeypatch.setattr("video_content_intelligence.pipeline.export_word", fail_word)
    pipeline = VideoPipeline(output_dir=tmp_path)

    result = pipeline.run_one({"transcript_text": "verified user transcript"})

    assert result.status is Status.FAILED
    assert result.error.code is ErrorCode.PROCESSING_ERROR
    assert not list(tmp_path.glob("video-*.json"))
    assert not list(tmp_path.glob("video-*.md"))
    assert not list(tmp_path.glob("video-*.docx"))


def test_pipeline_leaves_three_attempt_retry_policy_to_transcript_chain(
    tmp_path: Path,
) -> None:
    provider = RaisingProvider(
        PipelineError(ErrorCode.NETWORK_TIMEOUT, "Timed out.", retryable=True)
    )
    pipeline = VideoPipeline(
        output_dir=tmp_path, transcript_chain=TranscriptChain([provider])
    )

    result = pipeline.run_one({"media_path": "fixture.mp4"})

    assert result.status is Status.FAILED
    assert result.error.code is ErrorCode.TRANSCRIPT_UNAVAILABLE
    assert provider.calls == 3


def test_pipeline_does_not_retry_permanent_transcript_errors(tmp_path: Path) -> None:
    provider = RaisingProvider(
        PipelineError(ErrorCode.AUTH_REQUIRED, "Authentication required.")
    )
    pipeline = VideoPipeline(
        output_dir=tmp_path, transcript_chain=TranscriptChain([provider])
    )

    result = pipeline.run_one({"media_path": "fixture.mp4"})

    assert result.status is Status.FAILED
    assert result.error.code is ErrorCode.AUTH_REQUIRED
    assert provider.calls == 1


def test_live_url_without_verified_candidate_fails_and_ignores_page_description(
    tmp_path: Path,
) -> None:
    pipeline = VideoPipeline(output_dir=tmp_path)

    result = pipeline.run_one(
        {
            "url": "https://www.douyin.com/video/42",
            "host_payload": {"description": "Page copy must never become transcript"},
        }
    )

    assert result.status is Status.FAILED
    assert result.error.code is ErrorCode.TRANSCRIPT_UNAVAILABLE
    assert "host payload" in result.error.message.lower()
    assert result.transcript is None
    assert not list(tmp_path.glob("*.docx"))


def test_config_precedence_is_defaults_yaml_environment_then_cli(
    tmp_path: Path, monkeypatch: object
) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "output_dir: yaml-output\nwhisper_model: yaml-model\n", encoding="utf-8"
    )
    monkeypatch.setenv("VCI_OUTPUT_DIR", "env-output")
    monkeypatch.setenv("VCI_WHISPER_MODEL", "env-model")

    config = load_config(config_path, cli_overrides={"output_dir": "cli-output"})

    assert config.output_dir == Path("cli-output")
    assert config.whisper_model == "env-model"
    assert config.host_name == "local"


def test_manifest_second_commit_failure_restores_both_existing_files(
    tmp_path: Path, monkeypatch: object
) -> None:
    manifest_path = tmp_path / "batch-manifest.json"
    summary_path = tmp_path / "batch-summary.md"
    original_manifest = b"original manifest bytes\x00"
    original_summary = b"original summary bytes\x00"
    manifest_path.write_bytes(original_manifest)
    summary_path.write_bytes(original_summary)
    original_replace = Path.replace

    def fail_summary_commit(source: Path, target: Path) -> Path:
        if source.name == "batch-summary.md":
            raise OSError("second manifest commit failed")
        return original_replace(source, target)

    monkeypatch.setattr(Path, "replace", fail_summary_commit)

    result = VideoPipeline(output_dir=tmp_path).run_one(
        {"transcript_text": "verified transcript"}
    )

    assert result.status is Status.FAILED
    assert manifest_path.read_bytes() == original_manifest
    assert summary_path.read_bytes() == original_summary


def test_manifest_second_commit_failure_removes_both_new_files(
    tmp_path: Path, monkeypatch: object
) -> None:
    manifest_path = tmp_path / "batch-manifest.json"
    summary_path = tmp_path / "batch-summary.md"
    original_replace = Path.replace

    def fail_summary_commit(source: Path, target: Path) -> Path:
        if source.name == "batch-summary.md":
            raise OSError("second manifest commit failed")
        return original_replace(source, target)

    monkeypatch.setattr(Path, "replace", fail_summary_commit)

    result = VideoPipeline(output_dir=tmp_path).run_one(
        {"transcript_text": "verified transcript"}
    )

    assert result.status is Status.FAILED
    assert not manifest_path.exists()
    assert not summary_path.exists()


def _live_host_input(locator: str, *, host_name: str = "local") -> dict[str, object]:
    return {
        "url": "https://www.douyin.com/video/7123",
        "host_payload": {
            "host_name": host_name,
            "transcript_candidates": [
                {
                    "source_type": "host_subtitle",
                    "source_locator": locator,
                    "text": "verified host transcript",
                }
            ],
        },
    }


@pytest.mark.parametrize(
    "locator",
    [
        "https://other.invalid/video/7123",
        "https://www.douyin.com/video/9999",
    ],
)
def test_live_host_candidate_must_bind_to_requested_video(
    tmp_path: Path, locator: str
) -> None:
    result = VideoPipeline(output_dir=tmp_path).run_one(_live_host_input(locator))

    assert result.status is Status.FAILED
    assert result.error.code is ErrorCode.PROVENANCE_MISMATCH
    assert result.transcript is None
    assert not list(tmp_path.glob("video-*.docx"))


def test_live_host_candidate_with_same_video_id_continues_offline(
    tmp_path: Path,
) -> None:
    result = VideoPipeline(output_dir=tmp_path).run_one(
        _live_host_input("https://www.douyin.com/video/7123?from=trusted-host")
    )

    assert result.status is Status.SUCCEEDED
    assert result.transcript.raw_text == "verified host transcript"
    assert result.ref.video_id == "7123"
