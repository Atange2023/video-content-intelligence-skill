import pytest
from pydantic import ValidationError

from video_content_intelligence.models import (
    ContentClassification,
    SevenDimensionAnalysis,
    TranscriptArtifact,
)


def test_transcript_requires_nonempty_provenance():
    with pytest.raises(ValidationError):
        TranscriptArtifact(
            raw_text="\u9875\u9762\u6807\u9898",
            source_type="page_description",
            source_locator="",
        )


def test_transcript_derives_a_stable_content_hash():
    transcript = TranscriptArtifact(
        raw_text="\u771f\u5b9e\u5b57\u5e55\u5185\u5bb9",
        source_type="subtitle_file",
        source_locator="clip.srt",
    )

    expected_hash = "0ab134eaf485e7304f54db45509a3c6978c872f3515fee366d105019d22e9cd7"

    assert transcript.content_hash == expected_hash


@pytest.mark.parametrize("content_type", ["专业主题报告", "主题文章"])
def test_classification_accepts_only_semantic_content_types(content_type):
    classification = ContentClassification(
        content_type=content_type,
        confidence=0.5,
        evidence=[],
    )

    assert classification.content_type.value == content_type


def test_models_reject_unknown_fields():
    with pytest.raises(ValidationError):
        ContentClassification(
            content_type="专业主题报告",
            confidence=0.5,
            evidence=[],
            extra_field="not allowed",
        )


def test_seven_dimension_analysis_requires_all_fixed_keys():
    known = {"status": "known", "conclusion": "opening", "evidence": ["share"]}
    with pytest.raises(ValidationError):
        SevenDimensionAnalysis(
            dimensions={
                "hook": known,
                "structure": known,
                "value": known,
                "proof": known,
                "cta": known,
                "emotion": known,
            }
        )
