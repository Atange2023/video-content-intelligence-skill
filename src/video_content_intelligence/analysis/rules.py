# ruff: noqa: E501
"""Deterministic seven-dimensional analysis with exact source evidence."""

from __future__ import annotations

import re

from pydantic import model_validator

from video_content_intelligence.models import (
    AnalysisItem,
    AnalysisStatus,
    SevenDimensionAnalysis,
    StrictModel,
)

DIMENSION_KEYS = ("hook", "structure", "value", "proof", "cta", "emotion", "tags")
_UNKNOWN_CONCLUSION = "\u8bc1\u636e\u4e0d\u8db3\uff0c\u65e0\u6cd5\u5224\u65ad"
_MISSING_EVIDENCE = (
    "\u7f3a\u5c11\u8be5\u7ef4\u5ea6\u7684\u76f4\u63a5\u8bb2\u7a3f\u8bc1\u636e\u3002"
)
_CONSERVATIVE_UNKNOWN = {
    _UNKNOWN_CONCLUSION,
    "insufficient evidence",
    "cannot determine",
    "unable to determine",
}


class SourceBackedAnalysis(StrictModel):
    source_text: str
    dimensions: dict[str, AnalysisItem]

    @model_validator(mode="after")
    def validate_evidence(self) -> "SourceBackedAnalysis":
        SevenDimensionAnalysis(dimensions=self.dimensions)
        for key, item in self.dimensions.items():
            if item.status == AnalysisStatus.KNOWN and not item.evidence:
                raise ValueError(
                    f"{key} known requires at least one evidence substring"
                )
            if item.status == AnalysisStatus.UNKNOWN:
                if item.evidence != [_MISSING_EVIDENCE]:
                    raise ValueError(
                        f"{key} unknown requires the fixed missing-evidence explanation"
                    )
                if item.conclusion.strip() not in _CONSERVATIVE_UNKNOWN:
                    raise ValueError(
                        f"{key} unknown requires a conservative conclusion"
                    )
                continue
            for quote in item.evidence:
                if not quote.strip():
                    raise ValueError(f"{key} evidence must be non-empty")
                if quote not in self.source_text:
                    raise ValueError(
                        f"{key} evidence is not an exact substring of source text"
                    )
        return self


def _known(evidence: list[str], conclusion: str) -> AnalysisItem:
    if not evidence:
        return AnalysisItem(
            status=AnalysisStatus.UNKNOWN,
            conclusion=_UNKNOWN_CONCLUSION,
            evidence=[_MISSING_EVIDENCE],
        )
    return AnalysisItem(
        status=AnalysisStatus.KNOWN, conclusion=conclusion, evidence=evidence
    )


def _find_all(source_text: str, pattern: str) -> list[str]:
    return list(
        dict.fromkeys(match.group(0) for match in re.finditer(pattern, source_text))
    )


class RuleBasedAnalyzer:
    def analyze(self, source_text: str) -> SourceBackedAnalysis:
        sentences = re.findall(
            r"[^\u3002\uff01\uff1f\uff1b\n]+[\u3002\uff01\uff1f\uff1b]?", source_text
        )
        opening = sentences[0] if sentences else ""
        hook = (
            [opening]
            if opening
            and ("\uff1f" in opening or "!" in opening or "\uff01" in opening)
            else []
        )
        structure = _find_all(
            source_text,
            r"\u7b2c[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\d]+[\uff0c\u3001\uff1a:][^\u3002\uff01\uff1f\uff1b\n]*",
        )
        value = _find_all(
            source_text,
            r"[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\d]+\u4e2a(?:\u65b9\u6cd5|\u6b65\u9aa4|\u8981\u70b9)",
        )
        proof = _find_all(
            source_text,
            r"[^\u3002\uff01\uff1f\uff1b\n]*(?:\u6570\u636e|\u7814\u7a76|\u6848\u4f8b|\u5ba2\u6237|\u5b9e\u9a8c|\u7edf\u8ba1)[^\u3002\uff01\uff1f\uff1b\n]*",
        )
        cta = _find_all(
            source_text,
            r"(?:\u5173\u6ce8\u6211|\u70b9\u8d5e|\u8bc4\u8bba|\u6536\u85cf|\u8f6c\u53d1|\u79c1\u4fe1|\u70b9\u51fb)[^\u3002\uff01\uff1f\uff1b\n]*",
        )
        emotion = _find_all(
            source_text,
            r"(?:\u7126\u8651|\u5f00\u5fc3|\u6fc0\u52a8|\u5bb3\u6015|\u5931\u671b|\u6124\u6012|\u611f\u52a8|\u9057\u61be|\u62c5\u5fc3)",
        )
        tags = _find_all(source_text, r"#[^\s#\uff0c\u3002\uff01\uff1f\uff1b]+")
        return SourceBackedAnalysis(
            source_text=source_text,
            dimensions={
                "hook": _known(hook, "opening question or exclamation is present"),
                "structure": _known(structure, "numbered structure is explicit"),
                "value": _known(value, "explicit method count is present"),
                "proof": _known(proof, "explicit proof marker is present"),
                "cta": _known(cta, "explicit call to action is present"),
                "emotion": _known(emotion, "explicit emotion word is present"),
                "tags": _known(tags, "explicit hashtag is present"),
            },
        )
