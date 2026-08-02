# ruff: noqa: E501
"""Evidence-only binary content classification."""

from __future__ import annotations

import re

from video_content_intelligence.models import ContentClassification, ContentType

_REPORT_PATTERNS = (
    re.compile(
        r"[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\d]+\u4e2a(?:\u65b9\u6cd5|\u6b65\u9aa4|\u8981\u70b9)"
    ),
    re.compile(
        r"\u7b2c[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\d]+[\uff0c\u3001\uff1a:][^\u3002\uff01\uff1f\uff1b\n]*"
    ),
)
_ARTICLE_PATTERNS = (
    re.compile(r"\u6211\u7b2c\u4e00\u6b21[^\u3002\uff01\uff1f\uff1b\n]*"),
    re.compile(r"\u6211\u660e\u767d"),
    re.compile(r"\u6211\u53d1\u73b0"),
)
_SENTENCE_PATTERN = re.compile(
    r"[^\u3002\uff01\uff1f\uff1b\n]+[\u3002\uff01\uff1f\uff1b]?"
)


def _find_evidence(text: str, patterns: tuple[re.Pattern[str], ...]) -> list[str]:
    evidence: list[str] = []
    for pattern in patterns:
        for match in pattern.finditer(text):
            quote = match.group(0)
            if quote and quote not in evidence:
                evidence.append(quote)
    return evidence


def _fallback_evidence(source_text: str) -> str:
    for match in _SENTENCE_PATTERN.finditer(source_text):
        sentence = match.group(0).strip()
        if sentence:
            return sentence
    raise ValueError("classification requires a non-empty source sentence")


def classify_content(source_text: str) -> ContentClassification:
    report_evidence = _find_evidence(source_text, _REPORT_PATTERNS)
    article_evidence = _find_evidence(source_text, _ARTICLE_PATTERNS)
    if report_evidence:
        return ContentClassification(
            content_type=ContentType.PROFESSIONAL_TOPIC_REPORT,
            confidence=min(0.95, 0.55 + 0.1 * len(report_evidence)),
            evidence=report_evidence,
        )
    if article_evidence:
        return ContentClassification(
            content_type=ContentType.TOPIC_ARTICLE,
            confidence=min(0.9, 0.55 + 0.1 * len(article_evidence)),
            evidence=article_evidence,
        )
    return ContentClassification(
        content_type=ContentType.TOPIC_ARTICLE,
        confidence=0,
        evidence=[_fallback_evidence(source_text)],
    )
