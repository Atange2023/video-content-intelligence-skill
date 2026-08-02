# ruff: noqa: E501
import pytest

from video_content_intelligence.analysis.llm import OpenAICompatibleAnalyzer
from video_content_intelligence.analysis.rules import (
    RuleBasedAnalyzer,
    SourceBackedAnalysis,
)

_MISSING_EVIDENCE = (
    "\u7f3a\u5c11\u8be5\u7ef4\u5ea6\u7684\u76f4\u63a5\u8bb2\u7a3f\u8bc1\u636e\u3002"
)


def test_every_analysis_claim_has_source_evidence_or_unknown():
    result = RuleBasedAnalyzer().analyze(
        "\u4eca\u5929\u5206\u4eab\u4e09\u4e2a\u65b9\u6cd5\u3002\u7b2c\u4e00\uff0c\u5148\u8bb0\u5f55\uff1b\u7b2c\u4e8c\uff0c\u590d\u76d8\uff1b\u7b2c\u4e09\uff0c\u884c\u52a8\u3002"
    )

    assert set(result.dimensions) == {
        "hook",
        "structure",
        "value",
        "proof",
        "cta",
        "emotion",
        "tags",
    }
    for item in result.dimensions.values():
        assert item.status == "unknown" or all(
            quote in result.source_text for quote in item.evidence
        )


def test_rule_analyzer_marks_dimensions_without_evidence_as_unknown():
    result = RuleBasedAnalyzer().analyze(
        "\u4eca\u5929\u5206\u4eab\u4e09\u4e2a\u65b9\u6cd5\u3002\u7b2c\u4e00\uff0c\u5148\u8bb0\u5f55\uff1b\u7b2c\u4e8c\uff0c\u590d\u76d8\u3002"
    )

    assert result.dimensions["proof"].status == "unknown"
    assert result.dimensions["proof"].evidence == [_MISSING_EVIDENCE]
    assert result.dimensions["cta"].status == "unknown"
    assert result.dimensions["emotion"].status == "unknown"
    assert result.dimensions["tags"].status == "unknown"


def test_rule_analyzer_returns_exact_evidence_for_supported_dimensions():
    source = "\u4e3a\u4ec0\u4e48\u603b\u662f\u62d6\u5ef6\uff1f\u4eca\u5929\u5206\u4eab\u4e09\u4e2a\u65b9\u6cd5\u3002\u7b2c\u4e00\uff0c\u5148\u8bb0\u5f55\uff1b\u7b2c\u4e8c\uff0c\u590d\u76d8\uff1b\u7b2c\u4e09\uff0c\u884c\u52a8\u3002\u5173\u6ce8\u6211\u3002"

    result = RuleBasedAnalyzer().analyze(source)

    assert result.dimensions["hook"].evidence == [
        "\u4e3a\u4ec0\u4e48\u603b\u662f\u62d6\u5ef6\uff1f"
    ]
    assert result.dimensions["structure"].evidence == [
        "\u7b2c\u4e00\uff0c\u5148\u8bb0\u5f55",
        "\u7b2c\u4e8c\uff0c\u590d\u76d8",
        "\u7b2c\u4e09\uff0c\u884c\u52a8",
    ]
    assert result.dimensions["value"].evidence == ["\u4e09\u4e2a\u65b9\u6cd5"]
    assert result.dimensions["cta"].evidence == ["\u5173\u6ce8\u6211"]


def test_llm_analyzer_rejects_claim_evidence_not_in_source_text():
    analyzer = OpenAICompatibleAnalyzer(
        complete=lambda **_: {
            "dimensions": {
                key: {
                    "status": "known",
                    "conclusion": "supported",
                    "evidence": ["invented evidence"],
                }
                for key in (
                    "hook",
                    "structure",
                    "value",
                    "proof",
                    "cta",
                    "emotion",
                    "tags",
                )
            }
        }
    )

    with pytest.raises(ValueError, match="not an exact substring"):
        analyzer.analyze("\u539f\u6587\u53ea\u6709\u8fd9\u4e00\u53e5\u3002")


def test_llm_analyzer_accepts_valid_schema_from_injected_completion_only():
    source = "\u4e3a\u4ec0\u4e48\u62d6\u5ef6\uff1f\u5173\u6ce8\u6211\u3002"
    analyzer = OpenAICompatibleAnalyzer(
        complete=lambda **_: {
            "dimensions": {
                "hook": {
                    "status": "known",
                    "conclusion": "question opening",
                    "evidence": ["\u4e3a\u4ec0\u4e48\u62d6\u5ef6\uff1f"],
                },
                "structure": {
                    "status": "unknown",
                    "conclusion": "\u8bc1\u636e\u4e0d\u8db3\uff0c\u65e0\u6cd5\u5224\u65ad",
                    "evidence": [_MISSING_EVIDENCE],
                },
                "value": {
                    "status": "unknown",
                    "conclusion": "\u8bc1\u636e\u4e0d\u8db3\uff0c\u65e0\u6cd5\u5224\u65ad",
                    "evidence": [_MISSING_EVIDENCE],
                },
                "proof": {
                    "status": "unknown",
                    "conclusion": "\u8bc1\u636e\u4e0d\u8db3\uff0c\u65e0\u6cd5\u5224\u65ad",
                    "evidence": [_MISSING_EVIDENCE],
                },
                "cta": {
                    "status": "known",
                    "conclusion": "call to follow",
                    "evidence": ["\u5173\u6ce8\u6211"],
                },
                "emotion": {
                    "status": "unknown",
                    "conclusion": "\u8bc1\u636e\u4e0d\u8db3\uff0c\u65e0\u6cd5\u5224\u65ad",
                    "evidence": [_MISSING_EVIDENCE],
                },
                "tags": {
                    "status": "unknown",
                    "conclusion": "\u8bc1\u636e\u4e0d\u8db3\uff0c\u65e0\u6cd5\u5224\u65ad",
                    "evidence": [_MISSING_EVIDENCE],
                },
            }
        }
    )

    result = analyzer.analyze(source)

    assert result.source_text == source
    assert result.dimensions["hook"].evidence == [
        "\u4e3a\u4ec0\u4e48\u62d6\u5ef6\uff1f"
    ]


def test_source_backed_analysis_rejects_known_dimension_without_evidence():
    with pytest.raises(ValueError, match="known"):
        SourceBackedAnalysis(
            source_text="source",
            dimensions={
                key: {"status": "known", "conclusion": "supported", "evidence": []}
                for key in (
                    "hook",
                    "structure",
                    "value",
                    "proof",
                    "cta",
                    "emotion",
                    "tags",
                )
            },
        )


def test_source_backed_analysis_rejects_whitespace_only_evidence():
    with pytest.raises(ValueError, match="non-empty"):
        SourceBackedAnalysis(
            source_text="source",
            dimensions={
                key: {"status": "known", "conclusion": "supported", "evidence": ["   "]}
                for key in (
                    "hook",
                    "structure",
                    "value",
                    "proof",
                    "cta",
                    "emotion",
                    "tags",
                )
            },
        )


def test_unknown_dimension_uses_conservative_insufficient_evidence_conclusion():
    result = RuleBasedAnalyzer().analyze(
        "\u4eca\u5929\u5206\u4eab\u4e09\u4e2a\u65b9\u6cd5\u3002"
    )

    assert "\u8bc1\u636e\u4e0d\u8db3" in result.dimensions["proof"].conclusion


def test_llm_analyzer_rejects_whitespace_only_evidence():
    analyzer = OpenAICompatibleAnalyzer(
        complete=lambda **_: {
            "dimensions": {
                key: {"status": "known", "conclusion": "supported", "evidence": ["   "]}
                for key in (
                    "hook",
                    "structure",
                    "value",
                    "proof",
                    "cta",
                    "emotion",
                    "tags",
                )
            }
        }
    )

    with pytest.raises(ValueError, match="non-empty"):
        analyzer.analyze("source")


def test_source_backed_analysis_accepts_fixed_missing_evidence_explanation() -> None:
    result = SourceBackedAnalysis(
        source_text="source with no dimension markers",
        dimensions={
            key: {
                "status": "unknown",
                "conclusion": "insufficient evidence",
                "evidence": [_MISSING_EVIDENCE],
            }
            for key in (
                "hook",
                "structure",
                "value",
                "proof",
                "cta",
                "emotion",
                "tags",
            )
        },
    )

    assert result.dimensions["proof"].evidence == [_MISSING_EVIDENCE]
    assert _MISSING_EVIDENCE not in result.source_text


def test_source_backed_analysis_rejects_arbitrary_missing_evidence_explanation() -> (
    None
):
    with pytest.raises(ValueError, match="fixed missing-evidence explanation"):
        SourceBackedAnalysis(
            source_text="source with no dimension markers",
            dimensions={
                key: {
                    "status": "unknown",
                    "conclusion": "insufficient evidence",
                    "evidence": ["invented explanation"],
                }
                for key in (
                    "hook",
                    "structure",
                    "value",
                    "proof",
                    "cta",
                    "emotion",
                    "tags",
                )
            },
        )
