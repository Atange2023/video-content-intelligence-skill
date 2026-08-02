"""Human-readable Markdown export for successful video results."""

from __future__ import annotations

from pathlib import Path

from video_content_intelligence.models import VideoResult

from .common import output_path, require_succeeded, result_title, route_disclosure


def export_markdown(result: VideoResult, path: Path | str) -> Path:
    """Write a source-backed Markdown report from one VideoResult."""
    require_succeeded(result)
    assert result.transcript is not None
    assert result.processed_text is not None
    assert result.classification is not None
    assert result.analysis is not None
    target = output_path(path)
    analysis_lines: list[str] = []
    for label, item in result.analysis.dimensions.items():
        evidence = "; ".join(item.evidence) if item.evidence else "No direct evidence."
        analysis_lines.extend(
            [
                f"### {label}",
                f"- Status: {item.status.value}",
                f"- Conclusion: {item.conclusion}",
                f"- Evidence: {evidence}",
                "",
            ]
        )
    lines = [
        f"# {result_title(result)}",
        "",
        "## Source",
        f"- Canonical URL: {result.ref.canonical_url}",
        f"- Transcript hash: {result.transcript.content_hash}",
        "",
        "## Classification",
        f"- Content type: {result.classification.content_type.value}",
        f"- Confidence: {result.classification.confidence}",
        "",
        "## Provenance",
        f"- Transcript route: {route_disclosure(result)}",
        "",
        "## Analysis",
        *analysis_lines,
        "## Optimized Text",
        result.processed_text.optimized_text,
        "",
        "## Clean Transcript",
        result.processed_text.cleaned_transcript,
        "",
        "## Raw Transcript",
        result.processed_text.raw_transcript,
        "",
        "## Limitations",
        (
            "- Conclusions are limited to the supplied transcript and "
            "its recorded provenance."
        ),
        "- Unknown dimensions indicate insufficient direct transcript evidence.",
        "",
    ]
    target.write_text("\n".join(lines), encoding="utf-8")
    return target
