"""Stable UTF-8 JSON export for successful video results."""

from __future__ import annotations

import json
from pathlib import Path

from video_content_intelligence.models import VideoResult

from .common import output_path, require_succeeded, result_title


def export_json(result: VideoResult, path: Path | str) -> Path:
    """Write one succeeded result as consistently formatted JSON."""
    require_succeeded(result)
    target = output_path(path)
    payload = result.model_dump(mode="json")
    payload["title"] = result_title(result)
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target
