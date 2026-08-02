from __future__ import annotations

from dataclasses import dataclass

import pytest

from video_content_intelligence.errors import ErrorCode, PipelineError
from video_content_intelligence.http import (
    HttpResponse,
    RedirectPolicy,
    resolve_short_url,
)
from video_content_intelligence.models import Platform, VideoRef


@dataclass
class FakeTransport:
    responses: dict[str, list[HttpResponse | Exception]]

    def __post_init__(self) -> None:
        self.calls: list[str] = []
        self.timeouts: list[float | None] = []

    def request(self, url: str, timeout_seconds: float | None = None) -> HttpResponse:
        self.calls.append(url)
        self.timeouts.append(timeout_seconds)
        response = self.responses[url].pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def ref(url: str) -> VideoRef:
    return VideoRef(
        original_url=url,
        canonical_url=url,
        platform=Platform.DOUYIN,
        input_index=0,
    )


def policy(**overrides: int) -> RedirectPolicy:
    return RedirectPolicy(
        approved_host_suffixes=("douyin.com", "iesdouyin.com"),
        **overrides,
    )


def test_follows_allowed_redirects_and_extracts_douyin_video_id() -> None:
    transport = FakeTransport(
        {
            "https://v.douyin.com/x/": [
                HttpResponse(302, {"Location": "https://www.douyin.com/video/7123"})
            ],
            "https://www.douyin.com/video/7123": [HttpResponse(200)],
        }
    )

    result = resolve_short_url(ref("https://v.douyin.com/x/"), transport, policy())

    assert result.canonical_url == "https://www.douyin.com/video/7123"
    assert result.video_id == "7123"
    assert result.platform is Platform.DOUYIN


def test_rejects_redirect_outside_allowlist() -> None:
    transport = FakeTransport(
        {
            "https://v.douyin.com/x/": [
                HttpResponse(302, {"Location": "https://evil.example/file"})
            ]
        }
    )

    with pytest.raises(PipelineError) as exc:
        resolve_short_url(ref("https://v.douyin.com/x/"), transport, policy())

    assert exc.value.code is ErrorCode.UNSAFE_REDIRECT
    assert "evil.example" not in exc.value.message


def test_stops_after_the_configured_redirect_limit() -> None:
    transport = FakeTransport(
        {
            "https://v.douyin.com/a/": [
                HttpResponse(302, {"Location": "https://v.douyin.com/b/"})
            ],
            "https://v.douyin.com/b/": [
                HttpResponse(302, {"Location": "https://v.douyin.com/c/"})
            ],
        }
    )

    with pytest.raises(PipelineError) as exc:
        resolve_short_url(
            ref("https://v.douyin.com/a/"), transport, policy(max_redirects=1)
        )

    assert exc.value.code is ErrorCode.REDIRECT_LIMIT_EXCEEDED
    assert transport.calls == ["https://v.douyin.com/a/", "https://v.douyin.com/b/"]


def test_retries_timeout_then_returns_a_sanitized_error() -> None:
    transport = FakeTransport(
        {
            "https://v.douyin.com/x/": [
                TimeoutError("internal token=secret"),
                TimeoutError("internal token=secret"),
            ]
        }
    )

    with pytest.raises(PipelineError) as exc:
        resolve_short_url(
            ref("https://v.douyin.com/x/"), transport, policy(max_retries=1)
        )

    assert exc.value.code is ErrorCode.NETWORK_TIMEOUT
    assert exc.value.retryable is True
    assert "secret" not in exc.value.message
    assert transport.calls == ["https://v.douyin.com/x/", "https://v.douyin.com/x/"]


def test_treats_404_as_permanent_content_deletion() -> None:
    transport = FakeTransport({"https://v.douyin.com/x/": [HttpResponse(404)]})

    with pytest.raises(PipelineError) as exc:
        resolve_short_url(ref("https://v.douyin.com/x/"), transport, policy())

    assert exc.value.code is ErrorCode.CONTENT_DELETED
    assert exc.value.retryable is False


def test_retries_transient_503_responses_before_returning_a_retryable_error() -> None:
    transport = FakeTransport(
        {"https://v.douyin.com/x/": [HttpResponse(503), HttpResponse(503)]}
    )

    with pytest.raises(PipelineError) as exc:
        resolve_short_url(
            ref("https://v.douyin.com/x/"), transport, policy(max_retries=1)
        )

    assert exc.value.code is ErrorCode.HTTP_ERROR
    assert exc.value.retryable is True
    assert transport.calls == ["https://v.douyin.com/x/", "https://v.douyin.com/x/"]


def test_rejects_retry_limits_above_two() -> None:
    with pytest.raises(ValueError, match="max_retries"):
        policy(max_retries=3)


@pytest.mark.parametrize("status_code", [501, 599])
def test_retries_all_server_errors_at_most_three_times(status_code: int) -> None:
    transport = FakeTransport(
        {"https://v.douyin.com/x/": [HttpResponse(status_code)] * 3}
    )

    with pytest.raises(PipelineError) as exc:
        resolve_short_url(ref("https://v.douyin.com/x/"), transport, policy())

    assert exc.value.code is ErrorCode.HTTP_ERROR
    assert exc.value.retryable is True
    assert transport.calls == ["https://v.douyin.com/x/"] * 3


def test_does_not_allow_callers_to_add_an_untrusted_redirect_suffix() -> None:
    with pytest.raises(ValueError, match="approved"):
        RedirectPolicy(approved_host_suffixes=("example.com",))


def test_passes_the_policy_timeout_to_each_transport_request() -> None:
    transport = FakeTransport({"https://v.douyin.com/x/": [HttpResponse(200)]})

    resolve_short_url(
        ref("https://v.douyin.com/x/"),
        transport,
        policy(timeout_seconds=4.25),
    )

    assert transport.timeouts == [4.25]


def test_rejects_non_positive_timeout() -> None:
    with pytest.raises(ValueError, match="timeout_seconds"):
        policy(timeout_seconds=0)
