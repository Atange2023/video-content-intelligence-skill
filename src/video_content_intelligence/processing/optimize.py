"""Extractive formatting that never adds content claims."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OptimizedText:
    """A neutral presentation of source sentences with its audit trail."""

    text: str
    transformations: list[str]


def optimize_conservatively(source_text: str) -> OptimizedText:
    """Group verbatim source text under a neutral heading without new claims."""
    text = source_text.strip()
    if not text:
        return OptimizedText(text="", transformations=[])
    return OptimizedText(
        text=f"## 内容\n\n{text}",
        transformations=["added neutral heading", "grouped sourced sentences"],
    )
