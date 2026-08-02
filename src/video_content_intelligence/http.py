"""Transport boundary for safe, injected short-link resolution."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin, urlsplit

from .errors import ErrorCode, PipelineError
from .models import Platform, VideoRef

_ALLOWED_DOUYIN_SUFFIXES = ("douyin.com", "iesdouyin.com")


@dataclass(frozen=True)
class HttpResponse:
    """The minimal HTTP response shape required by the resolver."""

    status_code: int
    headers: Mapping[str, str] | None = None


class HttpTransport(Protocol):
    """Injected transport; implementations decide how HTTP is performed."""

    def request(self, url: str, timeout_seconds: float) -> HttpResponse: ...


@dataclass(frozen=True)
class RedirectPolicy:
    """Limits resolution to the fixed Douyin HTTP(S) host boundary."""

    approved_host_suffixes: tuple[str, ...] = _ALLOWED_DOUYIN_SUFFIXES
    max_redirects: int = 5
    max_retries: int = 2
    timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        if self.max_redirects < 0:
            raise ValueError("max_redirects must be non-negative")
        if not 0 <= self.max_retries <= 2:
            raise ValueError("max_retries must be between 0 and 2")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if any(
            suffix.lower().lstrip(".").rstrip(".") not in _ALLOWED_DOUYIN_SUFFIXES
            for suffix in self.approved_host_suffixes
        ):
            raise ValueError("approved_host_suffixes must be Douyin hosts")


def resolve_short_url(
    ref: VideoRef, transport: HttpTransport, policy: RedirectPolicy
) -> VideoRef:
    """Resolve a short URL without leaving the fixed Douyin host boundary."""
    current_url = _approved_url(ref.canonical_url)
    redirects = 0

    while True:
        response = _request_with_retries(
            current_url,
            transport,
            policy.max_retries,
            policy.timeout_seconds,
        )
        if response.status_code in {301, 302, 303, 307, 308}:
            if redirects >= policy.max_redirects:
                raise PipelineError(
                    ErrorCode.REDIRECT_LIMIT_EXCEEDED,
                    "Short-link redirect limit exceeded.",
                )
            location = _header(response.headers, "location")
            if not location:
                raise PipelineError(
                    ErrorCode.INVALID_RESPONSE,
                    "Short-link response omitted its redirect destination.",
                )
            current_url = _approved_url(urljoin(current_url, location))
            redirects += 1
            continue
        _raise_for_status(response.status_code)
        return VideoRef(
            original_url=ref.original_url,
            canonical_url=current_url,
            platform=_platform_for(current_url),
            video_id=_douyin_video_id(current_url),
            input_index=ref.input_index,
        )


def _request_with_retries(
    url: str,
    transport: HttpTransport,
    max_retries: int,
    timeout_seconds: float,
) -> HttpResponse:
    for attempt in range(max_retries + 1):
        try:
            response = transport.request(url, timeout_seconds)
        except TimeoutError as exc:
            if attempt == max_retries:
                raise PipelineError(
                    ErrorCode.NETWORK_TIMEOUT,
                    "Short-link resolution timed out.",
                    retryable=True,
                    cause=exc,
                ) from exc
            continue
        except Exception as exc:
            if attempt == max_retries:
                raise PipelineError(
                    ErrorCode.NETWORK_ERROR,
                    "Short-link resolution failed due to a network error.",
                    retryable=True,
                    cause=exc,
                ) from exc
            continue
        if 500 <= response.status_code <= 599 or response.status_code in {408, 429}:
            if attempt == max_retries:
                raise PipelineError(
                    ErrorCode.HTTP_ERROR,
                    "Short-link service is temporarily unavailable.",
                    retryable=True,
                )
            continue
        return response
    raise AssertionError("unreachable")


def _approved_url(url: str) -> str:
    parsed = urlsplit(url)
    hostname = parsed.hostname
    if parsed.scheme.lower() not in {"http", "https"} or not hostname:
        raise PipelineError(
            ErrorCode.INVALID_URL,
            "Short-link URL is not a valid HTTP(S) URL.",
        )
    if not any(
        _matches_suffix(hostname, suffix) for suffix in _ALLOWED_DOUYIN_SUFFIXES
    ):
        raise PipelineError(
            ErrorCode.UNSAFE_REDIRECT,
            "Short-link redirect destination is not an approved platform host.",
        )
    return url


def _matches_suffix(hostname: str, suffix: str) -> bool:
    normalized_host = hostname.lower().rstrip(".")
    normalized_suffix = suffix.lower().lstrip(".").rstrip(".")
    return normalized_host == normalized_suffix or normalized_host.endswith(
        f".{normalized_suffix}"
    )


def _header(headers: Mapping[str, str] | None, name: str) -> str | None:
    if headers is None:
        return None
    for key, value in headers.items():
        if key.lower() == name:
            return value
    return None


def _raise_for_status(status_code: int) -> None:
    if 200 <= status_code < 300:
        return
    if status_code == 404:
        raise PipelineError(
            ErrorCode.CONTENT_DELETED,
            "Short-link content was not found.",
        )
    raise PipelineError(
        ErrorCode.HTTP_ERROR,
        "Short-link service returned an HTTP error.",
    )


def _platform_for(url: str) -> Platform:
    hostname = urlsplit(url).hostname or ""
    is_douyin = _matches_suffix(hostname, "douyin.com")
    if is_douyin or _matches_suffix(hostname, "iesdouyin.com"):
        return Platform.DOUYIN
    return Platform.UNKNOWN


def _douyin_video_id(url: str) -> str | None:
    path = urlsplit(url).path
    parts = [part for part in path.split("/") if part]
    try:
        return parts[parts.index("video") + 1]
    except (ValueError, IndexError):
        return None
