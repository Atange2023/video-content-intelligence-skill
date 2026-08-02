from __future__ import annotations

import json

import pytest

from video_content_intelligence.adapters.base import PlatformAdapter
from video_content_intelligence.adapters.douyin import DouyinAdapter
from video_content_intelligence.adapters.stubs import UnsupportedPlatformAdapter
from video_content_intelligence.errors import ErrorCode, PipelineError
from video_content_intelligence.hosts.base import HostCapabilityProvider
from video_content_intelligence.hosts.payload import HostPayloadProvider
from video_content_intelligence.models import (
    CapabilityStatus,
    Platform,
    TranscriptSourceType,
    VideoRef,
)


def test_douyin_adapter_extracts_video_id_from_resolved_url() -> None:
    adapter = DouyinAdapter()
    short_ref = VideoRef(
        original_url="https://v.douyin.com/abc/",
        canonical_url="https://www.douyin.com/video/7123?previous_page=app_code_link",
        platform=Platform.DOUYIN,
        input_index=0,
    )

    result = adapter.adapt(short_ref)

    assert result.video_id == "7123"
    assert (
        result.canonical_url
        == "https://www.douyin.com/video/7123?previous_page=app_code_link"
    )
    assert isinstance(adapter, PlatformAdapter)


@pytest.mark.parametrize("platform", [Platform.BILIBILI, Platform.XIAOHONGSHU])
def test_unimplemented_platforms_have_explicit_capability_status(
    platform: Platform,
) -> None:
    adapter = UnsupportedPlatformAdapter(platform)

    assert adapter.capability_status is CapabilityStatus.NOT_IMPLEMENTED
    assert (
        adapter.adapt(
            VideoRef(
                original_url="https://example.invalid/video/1",
                canonical_url="https://example.invalid/video/1",
                platform=platform,
                input_index=0,
            )
        ).platform
        is platform
    )


def test_host_capabilities_explicitly_mark_bilibili_and_xiaohongshu_unavailable() -> (
    None
):
    provider = HostCapabilityProvider(host_name="fixture-host")

    assert provider.status_for(Platform.BILIBILI) is CapabilityStatus.UNAVAILABLE
    assert provider.status_for(Platform.XIAOHONGSHU) is CapabilityStatus.UNAVAILABLE


def test_host_payload_provider_returns_provenanced_text_artifact() -> None:
    provider = HostPayloadProvider(host_name="fixture-host")
    payload = json.dumps(
        {
            "host_name": "fixture-host",
            "source_type": "host_subtitle",
            "source_locator": "fixture://subtitles/7123",
            "text": "A host-provided transcript.",
        }
    )

    artifact = provider.load(payload)

    assert artifact.raw_text == "A host-provided transcript."
    assert artifact.source_type is TranscriptSourceType.HOST_SUBTITLE
    assert artifact.source_locator == "fixture://subtitles/7123"


def test_host_payload_provider_rejects_text_without_matching_host_provenance() -> None:
    provider = HostPayloadProvider(host_name="fixture-host")
    payload = json.dumps(
        {
            "host_name": "untrusted-host",
            "source_type": "host_subtitle",
            "source_locator": "fixture://subtitles/7123",
            "text": "Unprovenanced transcript.",
        }
    )

    with pytest.raises(PipelineError) as exc:
        provider.load(payload)

    assert exc.value.code is ErrorCode.VALIDATION_ERROR


def test_host_payload_provider_accepts_media_path_without_reading_it() -> None:
    provider = HostPayloadProvider(host_name="fixture-host")
    payload = json.dumps(
        {
            "host_name": "fixture-host",
            "source_type": "host_subtitle",
            "source_locator": "fixture://media/7123",
            "media_path": "C:/fixtures/7123.mp4",
        }
    )

    result = provider.load_payload(payload)

    assert result.media_path == "C:/fixtures/7123.mp4"
    assert result.text is None


def test_host_payload_provider_rejects_page_descriptions_as_transcripts() -> None:
    provider = HostPayloadProvider(host_name="fixture-host")
    payload = json.dumps(
        {
            "host_name": "fixture-host",
            "source_type": "page_description",
            "source_locator": "fixture://page/7123",
            "text": "This is only a page description.",
        }
    )

    with pytest.raises(PipelineError) as exc:
        provider.load(payload)

    assert exc.value.code is ErrorCode.VALIDATION_ERROR


def test_douyin_adapter_maps_explicit_fixture_metadata() -> None:
    metadata = DouyinAdapter().extract_metadata(
        {
            "title": "Fixture title",
            "author": "Fixture author",
            "description": "Fixture description",
            "tags": ["fixture", "douyin"],
            "duration_seconds": 12.5,
        }
    )

    assert metadata.title == "Fixture title"
    assert metadata.author == "Fixture author"
    assert metadata.tags == ["fixture", "douyin"]
    assert metadata.duration_seconds == 12.5


def test_douyin_adapter_returns_no_candidates_without_host_fixture_data() -> None:
    assert DouyinAdapter().extract_transcript_candidates({}) == []


def test_douyin_adapter_validates_structured_subtitle_candidates() -> None:
    candidates = DouyinAdapter().extract_transcript_candidates(
        {
            "transcript_candidates": [
                {
                    "source_type": "platform_subtitle",
                    "source_locator": "fixture://subtitle/7123",
                    "text": "Verified subtitle fixture.",
                }
            ]
        }
    )

    assert len(candidates) == 1
    assert candidates[0].source_type is TranscriptSourceType.PLATFORM_SUBTITLE
    assert candidates[0].source_locator == "fixture://subtitle/7123"
    assert candidates[0].text == "Verified subtitle fixture."


def test_douyin_adapter_rejects_page_description_candidates() -> None:
    with pytest.raises(PipelineError) as exc:
        DouyinAdapter().extract_transcript_candidates(
            {
                "transcript_candidates": [
                    {
                        "source_type": "page_description",
                        "source_locator": "fixture://page/7123",
                        "text": "Not a transcript.",
                    }
                ]
            }
        )

    assert exc.value.code is ErrorCode.VALIDATION_ERROR


def test_unsupported_adapter_satisfies_protocol_and_rejects_fixture_extraction() -> (
    None
):
    adapter = UnsupportedPlatformAdapter(Platform.BILIBILI)

    assert isinstance(adapter, PlatformAdapter)
    with pytest.raises(PipelineError) as metadata_error:
        adapter.extract_metadata({})
    with pytest.raises(PipelineError) as candidates_error:
        adapter.extract_transcript_candidates({})

    assert metadata_error.value.code is ErrorCode.UNSUPPORTED_PLATFORM
    assert candidates_error.value.code is ErrorCode.UNSUPPORTED_PLATFORM
