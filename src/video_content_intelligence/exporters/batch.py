"""Batch manifest and safe JSONL failure log exporters."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from video_content_intelligence.errors import ErrorCode
from video_content_intelligence.models import (
    BatchManifest,
    ProcessingStage,
    Status,
    VideoResult,
)

from .common import safe_filename

_SECRET_PATTERNS = (
    re.compile(
        r"(?i)\b(api[_-]?key|access_token|refresh_token|client_secret|"
        r"authorization|cookie|password|token|bearer)\s*=\s*[^\s,;]+"
    ),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]+"),
)
_SENSITIVE_MARKER = re.compile(
    r"(?i)authorization|x-api-key|api-key|api_key|token|access_token|"
    r"refresh_token|client_secret|cookie|password|bearer|basic|sk-"
)
_STACK_TRACE_MARKER = re.compile(
    r"(?i)traceback|stack\s*trace|file\s+['\"].*?['\"]\s*,\s*line\s+\d+|"
    r"\bat\s+<[^>]+>|\b[A-Za-z_][\w.]*?(?:error|exception)\s*:"
)


def _enum_value(value: object) -> object:
    return getattr(value, "value", value)


def _result_summary(result: VideoResult) -> dict[str, Any]:
    return {
        "canonical_url": result.ref.canonical_url,
        "status": result.status.value,
        "title": result.metadata.title if result.metadata else None,
        "error": result.error.to_dict() if result.error else None,
    }


def _existing_safe_output_files(output_files: list[str], directory: Path) -> list[str]:
    safe_files: list[str] = []
    for output_file in output_files:
        candidate = Path(output_file)
        if (
            candidate.name != output_file
            or candidate.name != safe_filename(candidate.name)
            or not (directory / candidate.name).is_file()
        ):
            continue
        safe_files.append(candidate.name)
    return safe_files


def export_batch_manifest(manifest: BatchManifest, directory: Path | str) -> Path:
    """Write a manifest whose counts are derived from its actual results."""
    target_directory = Path(directory)
    target_directory.mkdir(parents=True, exist_ok=True)
    results = manifest.results
    succeeded = sum(result.status is Status.SUCCEEDED for result in results)
    total = len(results)
    failed = sum(result.status is Status.FAILED for result in results)
    payload = {
        "failed": failed,
        "output_files": _existing_safe_output_files(
            manifest.output_files, target_directory
        ),
        "results": [_result_summary(result) for result in results],
        "succeeded": succeeded,
        "total": total,
    }
    manifest_path = target_directory / "batch-manifest.json"
    manifest_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary_path = target_directory / "batch-summary.md"
    summary_path.write_text(
        "\n".join(
            [
                "# Batch Summary",
                "",
                f"- Total: {total}",
                f"- Succeeded: {succeeded}",
                f"- Failed: {failed}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return manifest_path


def _validate_failure(failure: Mapping[str, object]) -> dict[str, object]:
    required = ("code", "stage", "url", "attempts", "message")
    if any(key not in failure for key in required):
        raise ValueError("Failure entry is missing a required stable field.")
    code = _enum_value(failure["code"])
    stage = _enum_value(failure["stage"])
    attempts = failure["attempts"]
    url = failure["url"]
    message = failure["message"]
    if code not in {item.value for item in ErrorCode}:
        raise ValueError("Failure code must be a stable error code.")
    if stage not in {item.value for item in ProcessingStage}:
        raise ValueError("Failure stage must be a stable processing stage.")
    if not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 0:
        raise ValueError("Failure attempts must be a non-negative integer.")
    if not isinstance(url, str) or not url:
        raise ValueError("Failure URL must be a non-empty string.")
    if not isinstance(message, str) or not message.strip():
        raise ValueError("Failure message must be a non-empty string.")
    return {
        "attempts": attempts,
        "code": code,
        "message": _sanitize_message(message),
        "stage": stage,
        "url": url,
    }


def _sanitize_message(message: str) -> str:
    """Replace any credential or stack diagnostic with a fixed safe summary."""
    if _SENSITIVE_MARKER.search(message):
        return "Sensitive error details omitted"
    if _STACK_TRACE_MARKER.search(message):
        return "Internal error details omitted"
    return message.splitlines()[0].strip()


def append_failure_jsonl(failure: Mapping[str, object], path: Path | str) -> Path:
    """Append one stable, redacted, traceback-free UTF-8 JSONL failure entry."""
    entry = _validate_failure(failure)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return target
