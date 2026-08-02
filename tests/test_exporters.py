from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
from docx import Document

from video_content_intelligence.errors import ErrorCode, PipelineError
from video_content_intelligence.exporters.batch import (
    append_failure_jsonl,
    export_batch_manifest,
)
from video_content_intelligence.exporters.common import safe_filename, unique_path
from video_content_intelligence.exporters.json_exporter import export_json
from video_content_intelligence.exporters.markdown_exporter import export_markdown
from video_content_intelligence.exporters.word_exporter import export_word
from video_content_intelligence.models import (
    AnalysisItem,
    BatchManifest,
    ContentClassification,
    ContentType,
    ProcessedText,
    ProcessingAttempt,
    ProcessingStage,
    SevenDimensionAnalysis,
    Status,
    TranscriptArtifact,
    TranscriptSourceType,
    VideoMetadata,
    VideoRef,
    VideoResult,
)

DIMENSIONS = ("hook", "structure", "value", "proof", "cta", "emotion", "tags")


def completed_result() -> VideoResult:
    return VideoResult(
        ref=VideoRef(
            original_url="https://v.example/watch?id=42",
            canonical_url="https://v.example/videos/42",
            platform="bilibili",
            video_id="42",
            input_index=0,
        ),
        status=Status.SUCCEEDED,
        metadata=VideoMetadata(
            title="A verified video: export / contract",
            author="Creator",
            description="A test fixture.",
            tags=["test", "export"],
        ),
        transcript=TranscriptArtifact(
            raw_text="The raw transcript is the canonical evidence.",
            source_type=TranscriptSourceType.SUBTITLE_FILE,
            source_locator="fixture://subtitles/42.vtt",
            language="en",
            confidence=0.98,
        ),
        processed_text=ProcessedText(
            raw_transcript="The raw transcript is the canonical evidence.",
            cleaned_transcript="The canonical evidence is the raw transcript.",
            optimized_text=(
                "## Content\n\nThe canonical evidence is the raw transcript."
            ),
            transformations=["removed filler", "added neutral heading"],
        ),
        classification=ContentClassification(
            content_type=ContentType.PROFESSIONAL_TOPIC_REPORT,
            confidence=0.82,
            evidence=["canonical evidence"],
        ),
        analysis=SevenDimensionAnalysis(
            dimensions={
                label: AnalysisItem(
                    status="known",
                    conclusion=f"{label} conclusion",
                    evidence=["canonical evidence"],
                )
                for label in DIMENSIONS
            }
        ),
        attempts=[
            ProcessingAttempt(
                stage=ProcessingStage.PROCESSING,
                method="fixture",
                attempt=1,
                status=Status.SUCCEEDED,
            )
        ],
    )


def failed_result() -> VideoResult:
    return VideoResult(
        ref=VideoRef(
            original_url="https://v.example/watch?id=gone",
            canonical_url="https://v.example/videos/gone",
            platform="bilibili",
            input_index=1,
        ),
        status=Status.FAILED,
        error=PipelineError(ErrorCode.TRANSCRIPT_UNAVAILABLE, "No transcript."),
    )


def test_json_markdown_and_word_share_one_video_result_contract(tmp_path: Path) -> None:
    result = completed_result()
    json_path = tmp_path / "result.json"
    markdown_path = tmp_path / "result.md"
    word_path = tmp_path / "result.docx"

    export_json(result, json_path)
    export_markdown(result, markdown_path)
    export_word(result, word_path)

    json_payload = json.loads(json_path.read_text(encoding="utf-8"))
    markdown = markdown_path.read_text(encoding="utf-8")
    word_text = "\n".join(
        paragraph.text for paragraph in Document(word_path).paragraphs
    )
    title = result.metadata.title
    transcript_hash = result.transcript.content_hash
    classification = result.classification.content_type.value
    assert classification == "专业主题报告"
    raw_transcript = result.transcript.raw_text
    route = (
        f"{result.transcript.source_type.value} via {result.transcript.source_locator}"
    )

    assert json_path.read_text(encoding="utf-8").startswith("{\n  ")
    assert json_payload["metadata"]["title"] == title
    assert json_payload["transcript"]["content_hash"] == transcript_hash
    assert json_payload["classification"]["content_type"] == classification
    assert json_payload["processed_text"]["raw_transcript"] == raw_transcript
    assert json_payload["ref"]["canonical_url"] == result.ref.canonical_url
    assert "## Provenance" in markdown
    assert "## Limitations" in markdown

    for text in (title, transcript_hash, classification, raw_transcript, route):
        assert text in markdown
        assert text in word_text
    for label in DIMENSIONS:
        assert label in json_payload["analysis"]["dimensions"]
        assert label in markdown
        assert label in word_text


def test_word_is_a_structurally_valid_a4_document_with_required_sections(
    tmp_path: Path,
) -> None:
    word_path = tmp_path / "result.docx"

    export_word(completed_result(), word_path)

    with zipfile.ZipFile(word_path) as archive:
        assert "word/document.xml" in archive.namelist()
    document = Document(word_path)
    section = document.sections[0]
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)

    assert section.page_width.cm == pytest.approx(21.0, abs=0.01)
    assert section.page_height.cm == pytest.approx(29.7, abs=0.01)
    assert section.top_margin.cm == pytest.approx(2.54, abs=0.01)
    assert section.bottom_margin.cm == pytest.approx(2.54, abs=0.01)
    assert section.left_margin.cm == pytest.approx(3.17, abs=0.01)
    assert section.right_margin.cm == pytest.approx(3.17, abs=0.01)
    assert document.styles["Normal"].font.name == "Microsoft YaHei"
    assert "\ufffd" not in text
    for required_section in ("Provenance", "Analysis", "Raw Transcript", "Limitations"):
        assert required_section in text


def test_safe_filename_removes_invalid_and_reserved_windows_names(
    tmp_path: Path,
) -> None:
    assert safe_filename("CON. ") == "untitled"
    assert safe_filename("A <safe> title?.json") == "A safe title.json"
    assert safe_filename("nested/path\\title. ") == "nestedpathtitle"

    first = unique_path(tmp_path, "A safe title", ".json")
    first.write_text("first", encoding="utf-8")
    assert (
        unique_path(tmp_path, "A safe title", ".json").name == "A safe title (2).json"
    )


def test_failure_log_appends_safe_stable_entries(tmp_path: Path) -> None:
    failure_path = tmp_path / "failures.jsonl"
    failure = {
        "code": ErrorCode.NETWORK_TIMEOUT,
        "stage": ProcessingStage.ACQUISITION,
        "url": "https://v.example/videos/42",
        "attempts": 3,
        "message": "Timed out after retrying.",
        "traceback": "must not be written",
        "token": "must not be written",
    }

    append_failure_jsonl(failure, failure_path)
    append_failure_jsonl(failure, failure_path)

    entries = [
        json.loads(line)
        for line in failure_path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(entries) == 2
    assert entries[0] == {
        "attempts": 3,
        "code": "network_timeout",
        "message": "Timed out after retrying.",
        "stage": "acquisition",
        "url": "https://v.example/videos/42",
    }


def test_batch_manifest_summarizes_results_and_excludes_failed_success_documents(
    tmp_path: Path,
) -> None:
    manifest = BatchManifest(
        total=2,
        succeeded=1,
        failed=1,
        results=[completed_result(), failed_result()],
        output_files=["result.json", "result.md", "result.docx"],
    )

    manifest_path = export_batch_manifest(manifest, tmp_path)

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert payload["total"] == 2
    assert payload["succeeded"] == 1
    assert payload["failed"] == 1
    assert not list(tmp_path.glob("*gone*.json"))
    assert not list(tmp_path.glob("*gone*.md"))
    assert not list(tmp_path.glob("*gone*.docx"))


@pytest.mark.parametrize("extension", ["json", "md", "docx"])
def test_failed_videos_never_receive_success_documents(
    tmp_path: Path, extension: str
) -> None:
    result = failed_result()
    target = tmp_path / f"failed.{extension}"
    exporter = {"json": export_json, "md": export_markdown, "docx": export_word}[
        extension
    ]

    with pytest.raises(ValueError, match="succeeded"):
        exporter(result, target)

    assert not target.exists()


@pytest.mark.parametrize(
    ("exporter", "suffix"),
    [(export_json, ".json"), (export_markdown, ".md"), (export_word, ".docx")],
)
def test_exporters_sanitize_the_final_filename_and_resolve_collisions(
    tmp_path: Path, exporter: object, suffix: str
) -> None:
    parent = tmp_path / "caller parent"
    parent.mkdir()
    reserved = parent / f"CON. {suffix}"
    trailing = parent / f"trailing. {suffix}"
    duplicate = parent / f"duplicate{suffix}"
    duplicate.write_text("existing", encoding="utf-8")

    reserved_output = exporter(completed_result(), reserved)
    trailing_output = exporter(completed_result(), trailing)
    collision_output = exporter(completed_result(), duplicate)

    assert reserved_output == parent / f"untitled{suffix}"
    assert trailing_output == parent / f"trailing{suffix}"
    assert collision_output == parent / f"duplicate (2){suffix}"
    assert all(
        path.exists() for path in (reserved_output, trailing_output, collision_output)
    )


def test_batch_manifest_derives_counts_and_lists_only_existing_safe_outputs(
    tmp_path: Path,
) -> None:
    existing = tmp_path / "result.json"
    existing.write_text("{}", encoding="utf-8")
    manifest = BatchManifest(
        total=99,
        succeeded=77,
        failed=22,
        results=[completed_result(), failed_result()],
        output_files=["result.json", "missing.md", "../outside.json"],
    )

    manifest_path = export_batch_manifest(manifest, tmp_path)

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert payload["total"] == 2
    assert payload["succeeded"] == 1
    assert payload["failed"] == 1
    assert payload["output_files"] == ["result.json"]


def test_failure_log_redacts_secrets_and_drops_traceback_lines(tmp_path: Path) -> None:
    failure_path = tmp_path / "failures.jsonl"
    failure = {
        "code": ErrorCode.NETWORK_TIMEOUT,
        "stage": ProcessingStage.ACQUISITION,
        "url": "https://v.example/videos/42",
        "attempts": 3,
        "message": (
            "Request failed api_key=private token=secret Bearer abc.def "
            "sk-abcdef123456.\n"
            "Traceback (most recent call last):\nprivate stack detail"
        ),
    }

    append_failure_jsonl(failure, failure_path)

    entry = json.loads(failure_path.read_text(encoding="utf-8"))
    assert entry["message"] == "Sensitive error details omitted"
    assert "Traceback" not in entry["message"]
    with pytest.raises(ValueError, match="attempts"):
        append_failure_jsonl({**failure, "attempts": "3"}, failure_path)


def test_missing_title_uses_the_same_canonical_url_fallback_in_all_formats(
    tmp_path: Path,
) -> None:
    result = completed_result()
    assert result.metadata is not None
    result.metadata.title = None
    json_path = export_json(result, tmp_path / "untitled.json")
    markdown_path = export_markdown(result, tmp_path / "untitled.md")
    word_path = export_word(result, tmp_path / "untitled.docx")
    fallback = result.ref.canonical_url

    json_payload = json.loads(json_path.read_text(encoding="utf-8"))
    markdown = markdown_path.read_text(encoding="utf-8")
    word_text = "\n".join(
        paragraph.text for paragraph in Document(word_path).paragraphs
    )
    assert json_payload["title"] == fallback
    assert fallback in markdown
    assert fallback in word_text


@pytest.mark.parametrize(
    "message",
    [
        "Traceback (most recent call last):\nsecret stack frame",
        'File "worker.py", line 9, in process\nsecret stack frame',
    ],
)
def test_failure_log_replaces_first_line_stack_traces_with_fixed_summary(
    tmp_path: Path, message: str
) -> None:
    failure_path = tmp_path / "failures.jsonl"
    append_failure_jsonl(
        {
            "code": ErrorCode.NETWORK_TIMEOUT,
            "stage": ProcessingStage.ACQUISITION,
            "url": "https://v.example/videos/42",
            "attempts": 1,
            "message": message,
        },
        failure_path,
    )

    entry = json.loads(failure_path.read_text(encoding="utf-8"))
    assert entry["message"] == "Internal error details omitted"


def test_failure_log_redacts_access_tokens_and_sensitive_keys(tmp_path: Path) -> None:
    failure_path = tmp_path / "failures.jsonl"
    append_failure_jsonl(
        {
            "code": ErrorCode.NETWORK_TIMEOUT,
            "stage": ProcessingStage.ACQUISITION,
            "url": "https://v.example/videos/42",
            "attempts": 1,
            "message": (
                "Failed access_token=one refresh_token=two client_secret=three "
                "authorization=four cookie=five password=six Bearer seven sk-eight"
            ),
        },
        failure_path,
    )

    entry = json.loads(failure_path.read_text(encoding="utf-8"))
    assert entry["message"] == "Sensitive error details omitted"


def test_batch_manifest_counts_only_explicitly_failed_results(tmp_path: Path) -> None:
    pending = completed_result().model_copy(update={"status": Status.PENDING})
    skipped = completed_result().model_copy(update={"status": Status.SKIPPED})
    manifest = BatchManifest(
        total=4,
        succeeded=1,
        failed=3,
        results=[completed_result(), failed_result(), pending, skipped],
    )

    manifest_path = export_batch_manifest(manifest, tmp_path)

    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert payload["total"] == 4
    assert payload["succeeded"] == 1
    assert payload["failed"] == 1


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Authorization: Basic abc123", "Sensitive error details omitted"),
        ("X-API-Key: abc123", "Sensitive error details omitted"),
        ("Cookie: session=abc123", "Sensitive error details omitted"),
        (
            "Stack trace: private implementation detail",
            "Internal error details omitted",
        ),
    ],
)
def test_failure_log_uses_fixed_summary_for_any_sensitive_or_stack_marker(
    tmp_path: Path, message: str, expected: str
) -> None:
    failure_path = tmp_path / "failures.jsonl"
    append_failure_jsonl(
        {
            "code": ErrorCode.NETWORK_TIMEOUT,
            "stage": ProcessingStage.ACQUISITION,
            "url": "https://v.example/videos/42",
            "attempts": 1,
            "message": message,
        },
        failure_path,
    )

    entry = json.loads(failure_path.read_text(encoding="utf-8"))
    assert entry["message"] == expected
