"""Word document export for successful, source-backed video results."""

from __future__ import annotations

from pathlib import Path

from docx import Document as create_document
from docx.document import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.styles.style import ParagraphStyle

from video_content_intelligence.models import VideoResult

from .common import output_path, require_succeeded, result_title, route_disclosure

_FONT = "Microsoft YaHei"


def _set_font(style: ParagraphStyle, size: float | None = None) -> None:
    font = style.font
    font.name = _FONT
    if size is not None:
        font.size = Pt(size)
    style._element.rPr.rFonts.set(qn("w:ascii"), _FONT)
    style._element.rPr.rFonts.set(qn("w:hAnsi"), _FONT)
    style._element.rPr.rFonts.set(qn("w:eastAsia"), _FONT)


def _configure_document(document: Document) -> None:
    section = document.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(3.17)
    section.right_margin = Cm(3.17)
    for style_name, size in (
        ("Normal", 10.5),
        ("Title", 18),
        ("Heading 1", 14),
        ("Heading 2", 12),
    ):
        _set_font(document.styles[style_name], size)
    if "Export Body" not in document.styles:
        body = document.styles.add_style("Export Body", WD_STYLE_TYPE.PARAGRAPH)
        body.base_style = document.styles["Normal"]
        _set_font(body, 10.5)


def _add_heading(document: Document, text: str, level: int) -> None:
    document.add_heading(text, level=level)


def export_word(result: VideoResult, path: Path | str) -> Path:
    """Write a real-heading DOCX report from one successful VideoResult."""
    require_succeeded(result)
    assert result.transcript is not None
    assert result.processed_text is not None
    assert result.classification is not None
    assert result.analysis is not None
    target = output_path(path)
    document = create_document()
    _configure_document(document)
    document.add_heading(result_title(result), level=0)
    _add_heading(document, "Source", 1)
    document.add_paragraph(
        f"Canonical URL: {result.ref.canonical_url}", style="Export Body"
    )
    document.add_paragraph(
        f"Transcript hash: {result.transcript.content_hash}", style="Export Body"
    )
    _add_heading(document, "Classification", 1)
    document.add_paragraph(
        f"Content type: {result.classification.content_type.value}", style="Export Body"
    )
    document.add_paragraph(
        f"Confidence: {result.classification.confidence}", style="Export Body"
    )
    _add_heading(document, "Provenance", 1)
    document.add_paragraph(
        f"Transcript route: {route_disclosure(result)}", style="Export Body"
    )
    _add_heading(document, "Analysis", 1)
    for label, item in result.analysis.dimensions.items():
        _add_heading(document, label, 2)
        document.add_paragraph(f"Status: {item.status.value}", style="Export Body")
        document.add_paragraph(f"Conclusion: {item.conclusion}", style="Export Body")
        evidence = "; ".join(item.evidence) if item.evidence else "No direct evidence."
        document.add_paragraph(f"Evidence: {evidence}", style="Export Body")
    _add_heading(document, "Optimized Text", 1)
    document.add_paragraph(result.processed_text.optimized_text, style="Export Body")
    _add_heading(document, "Clean Transcript", 1)
    document.add_paragraph(
        result.processed_text.cleaned_transcript, style="Export Body"
    )
    _add_heading(document, "Raw Transcript", 1)
    document.add_paragraph(result.processed_text.raw_transcript, style="Export Body")
    _add_heading(document, "Limitations", 1)
    document.add_paragraph(
        (
            "Conclusions are limited to the supplied transcript and "
            "its recorded provenance."
        ),
        style="Export Body",
    )
    document.add_paragraph(
        "Unknown dimensions indicate insufficient direct transcript evidence.",
        style="Export Body",
    )
    document.save(str(target))
    return target
