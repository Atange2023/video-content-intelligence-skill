"""Stable, structured errors used across the processing pipeline."""

from enum import StrEnum


class ErrorCode(StrEnum):
    """Error codes that callers can handle without parsing messages."""

    ACCESS_DENIED = "access_denied"
    AUTH_REQUIRED = "auth_required"
    CAPTCHA_REQUIRED = "captcha_required"
    CONTENT_DELETED = "content_deleted"
    DEPENDENCY_MISSING = "dependency_missing"
    HTTP_ERROR = "http_error"
    INVALID_RESPONSE = "invalid_response"
    INVALID_URL = "invalid_url"
    NETWORK_ERROR = "network_error"
    NETWORK_TIMEOUT = "network_timeout"
    PRIVATE_CONTENT = "private_content"
    PROVENANCE_MISMATCH = "provenance_mismatch"
    PROCESSING_ERROR = "processing_error"
    REDIRECT_LIMIT_EXCEEDED = "redirect_limit_exceeded"
    TRANSCRIPT_UNAVAILABLE = "transcript_unavailable"
    UNSAFE_REDIRECT = "unsafe_redirect"
    UNSUPPORTED_PLATFORM = "unsupported_platform"
    VALIDATION_ERROR = "validation_error"


class PipelineError(Exception):
    """A pipeline failure with a stable code and safe user-facing message."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        cause: Exception | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.cause = cause

    def to_dict(self) -> dict[str, str | bool]:
        """Return a serializable error payload without exposing exception details."""
        return {
            "code": self.code.value,
            "message": self.message,
            "retryable": self.retryable,
        }
