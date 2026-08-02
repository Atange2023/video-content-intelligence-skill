# ruff: noqa: E501
from video_content_intelligence.processing.classify import classify_content
from video_content_intelligence.processing.clean import clean_transcript
from video_content_intelligence.processing.optimize import optimize_conservatively


def test_clean_transcript_removes_adjacent_oral_repetition_and_fillers():
    result = clean_transcript(
        "\u90a3\u4e2a\uff0c\u90a3\u4e2a\uff0c\u4eca\u5929\u6211\u4eec\u5206\u4eab\u65b9\u6cd5\u3002\u55ef\uff0c\u55ef\uff0c\u5f00\u59cb\u3002"
    )

    assert (
        result.text
        == "\u4eca\u5929\u6211\u4eec\u5206\u4eab\u65b9\u6cd5\u3002\u5f00\u59cb\u3002"
    )
    assert result.transformations == [
        "removed adjacent repeated fragment: \u90a3\u4e2a",
        "removed filler: \u90a3\u4e2a",
        "removed filler: \u55ef",
    ]


def test_clean_transcript_preserves_named_entities_numbers_and_chinese_punctuation():
    result = clean_transcript(
        "2026\u5e74\uff0cOpenAI \u5728\u5317\u4eac\u53d1\u5e03\u3002\u8fd9\u4e2a\u8fd9\u4e2a\u6848\u4f8b\u4fdd\u7559\uff1f"
    )

    assert (
        result.text
        == "2026\u5e74\uff0cOpenAI \u5728\u5317\u4eac\u53d1\u5e03\u3002\u8fd9\u4e2a\u8fd9\u4e2a\u6848\u4f8b\u4fdd\u7559\uff1f"
    )


def test_classify_content_uses_report_evidence_when_source_has_numbered_methods():
    result = classify_content(
        "\u4eca\u5929\u5206\u4eab\u4e09\u4e2a\u65b9\u6cd5\uff1a\u7b2c\u4e00\uff0c\u8bb0\u5f55\uff1b\u7b2c\u4e8c\uff0c\u590d\u76d8\uff1b\u7b2c\u4e09\uff0c\u884c\u52a8\u3002"
    )

    assert result.content_type == "专业主题报告"
    assert result.evidence == [
        "\u4e09\u4e2a\u65b9\u6cd5",
        "\u7b2c\u4e00\uff0c\u8bb0\u5f55",
        "\u7b2c\u4e8c\uff0c\u590d\u76d8",
        "\u7b2c\u4e09\uff0c\u884c\u52a8",
    ]


def test_classify_content_uses_article_evidence_when_source_is_personal_narrative():
    result = classify_content(
        "\u4e0a\u5468\u6211\u7b2c\u4e00\u6b21\u53bb\u5317\u4eac\u51fa\u5dee\u3002\u540e\u6765\u6211\u660e\u767d\uff0c\u8010\u5fc3\u6bd4\u901f\u5ea6\u91cd\u8981\u3002"
    )

    assert result.content_type == "主题文章"
    assert result.evidence == [
        "\u6211\u7b2c\u4e00\u6b21\u53bb\u5317\u4eac\u51fa\u5dee",
        "\u6211\u660e\u767d",
    ]


def test_classify_content_fallback_uses_a_nonempty_source_sentence_as_evidence():
    source = "\u5929\u7a7a\u5f88\u84dd\u3002"

    result = classify_content(source)

    assert result.content_type == "主题文章"
    assert result.evidence == [source]
    assert result.confidence == 0


def test_optimize_conservatively_keeps_each_factual_sentence_verbatim():
    source = "2026\u5e74\uff0cOpenAI \u5728\u5317\u4eac\u53d1\u5e03\u3002\u7b2c\u4e00\uff0c\u8bb0\u5f55\u95ee\u9898\u3002\u7b2c\u4e8c\uff0c\u590d\u76d8\u7ed3\u679c\u3002"

    result = optimize_conservatively(source)

    assert (
        result.text
        == "## \u5185\u5bb9\n\n2026\u5e74\uff0cOpenAI \u5728\u5317\u4eac\u53d1\u5e03\u3002\u7b2c\u4e00\uff0c\u8bb0\u5f55\u95ee\u9898\u3002\u7b2c\u4e8c\uff0c\u590d\u76d8\u7ed3\u679c\u3002"
    )
    assert result.transformations == [
        "added neutral heading",
        "grouped sourced sentences",
    ]
    for sentence in [
        "2026\u5e74\uff0cOpenAI \u5728\u5317\u4eac\u53d1\u5e03\u3002",
        "\u7b2c\u4e00\uff0c\u8bb0\u5f55\u95ee\u9898\u3002",
        "\u7b2c\u4e8c\uff0c\u590d\u76d8\u7ed3\u679c\u3002",
    ]:
        assert sentence in result.text
