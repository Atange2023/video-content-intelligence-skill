import pytest

from video_content_intelligence.links import (
    canonicalize_url,
    deduplicate_refs,
    extract_video_refs,
)
from video_content_intelligence.models import Platform, VideoRef


def test_extracts_douyin_links_in_order_and_strips_punctuation():
    refs = extract_video_refs(
        "\u7532 https://v.douyin.com/AbC1/\uff0c\u4e59 https://www.douyin.com/video/7123\u3002"
    )

    assert [ref.canonical_url for ref in refs] == [
        "https://v.douyin.com/AbC1/",
        "https://www.douyin.com/video/7123",
    ]
    assert [ref.input_index for ref in refs] == [0, 1]


def test_extracts_iesdouyin_link_and_marks_it_as_douyin():
    refs = extract_video_refs(
        "\u94fe\u63a5\uff1ahttps://www.iesdouyin.com/share/video/9988?foo=bar\uff01"
    )

    assert len(refs) == 1
    assert refs[0].canonical_url == "https://www.iesdouyin.com/share/video/9988?foo=bar"
    assert refs[0].platform is Platform.DOUYIN
    assert refs[0].video_id == "9988"


@pytest.mark.parametrize(
    "text",
    [
        "https://douyin.com.evil/video/1",
        "https://v.douyin.com.evil/AbC1/",
    ],
)
def test_ignores_hostnames_that_only_start_with_supported_douyin_domains(text):
    assert extract_video_refs(text) == []


def test_extracts_links_with_full_width_and_english_trailing_punctuation():
    refs = extract_video_refs(
        "https://www.douyin.com/video/7123\uff09 (https://www.douyin.com/video/7124)."
    )

    assert [ref.canonical_url for ref in refs] == [
        "https://www.douyin.com/video/7123",
        "https://www.douyin.com/video/7124",
    ]


def test_canonicalize_url_rejects_non_http_schemes():
    with pytest.raises(ValueError, match="HTTP or HTTPS"):
        canonicalize_url("ftp://v.douyin.com/AbC1/")


def test_deduplicate_refs_keeps_first_exact_url_and_same_video_id():
    refs = [
        VideoRef(
            original_url="https://www.douyin.com/video/7123",
            canonical_url="https://www.douyin.com/video/7123",
            platform="douyin",
            video_id="7123",
            input_index=0,
        ),
        VideoRef(
            original_url="https://www.douyin.com/video/7123",
            canonical_url="https://www.douyin.com/video/7123",
            platform="douyin",
            video_id="7123",
            input_index=1,
        ),
        VideoRef(
            original_url="https://www.iesdouyin.com/share/video/7123",
            canonical_url="https://www.iesdouyin.com/share/video/7123",
            platform="douyin",
            video_id="7123",
            input_index=2,
        ),
        VideoRef(
            original_url="https://v.douyin.com/AbC1/",
            canonical_url="https://v.douyin.com/AbC1/",
            platform="douyin",
            input_index=3,
        ),
        VideoRef(
            original_url="https://v.douyin.com/AbC1/",
            canonical_url="https://v.douyin.com/AbC1/",
            platform="douyin",
            input_index=4,
        ),
    ]

    assert [ref.input_index for ref in deduplicate_refs(refs)] == [0, 3]


def test_extract_video_refs_ignores_invalid_port_without_aborting_later_matches():
    refs = extract_video_refs(
        "bad https://douyin.com:99999/video/1 good https://www.douyin.com/video/2"
    )

    assert [ref.video_id for ref in refs] == ["2"]
