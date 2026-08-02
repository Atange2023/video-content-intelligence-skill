"""Shared Pydantic data contracts for the video-content pipeline."""

from __future__ import annotations

from enum import StrEnum
from hashlib import sha256
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .errors import ErrorCode, PipelineError


class StrictModel(BaseModel):
    """Base model that rejects fields outside the documented contract."""

    model_config = ConfigDict(extra="forbid")


class Platform(StrEnum):
    DOUYIN = "douyin"
    BILIBILI = "bilibili"
    XIAOHONGSHU = "xiaohongshu"
    UNKNOWN = "unknown"


class CapabilityStatus(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    NOT_IMPLEMENTED = "not_implemented"


class TranscriptSourceType(StrEnum):
    HOST_SUBTITLE = "host_subtitle"
    LOCAL_TRANSCRIPTION = "local_transcription"
    PAGE_DESCRIPTION = "page_description"
    PLATFORM_SUBTITLE = "platform_subtitle"
    SUBTITLE_FILE = "subtitle_file"
    USER_TRANSCRIPT = "user_transcript"


class ProcessingStage(StrEnum):
    ACQUISITION = "acquisition"
    ANALYSIS = "analysis"
    LINKS = "links"
    OUTPUT = "output"
    PROCESSING = "processing"


class Status(StrEnum):
    FAILED = "failed"
    PENDING = "pending"
    SKIPPED = "skipped"
    SUCCEEDED = "succeeded"


class ContentType(StrEnum):
    PROFESSIONAL_TOPIC_REPORT = "专业主题报告"
    TOPIC_ARTICLE = "主题文章"


class AnalysisStatus(StrEnum):
    KNOWN = "known"
    UNKNOWN = "unknown"


class VideoRef(StrictModel):
    original_url: str
    canonical_url: str
    platform: Platform
    video_id: str | None = None
    input_index: int = Field(ge=0)


class VideoMetadata(StrictModel):
    title: str | None = None
    author: str | None = None
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    duration_seconds: float | None = Field(default=None, ge=0)
    published_at: str | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)


class TranscriptArtifact(StrictModel):
    raw_text: str = Field(min_length=1)
    source_type: TranscriptSourceType
    source_locator: str = Field(min_length=1)
    language: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    content_hash: str = ""

    @model_validator(mode="after")
    def derive_content_hash(self) -> TranscriptArtifact:
        self.content_hash = sha256(self.raw_text.encode("utf-8")).hexdigest()
        return self


class ProcessedText(StrictModel):
    raw_transcript: str
    cleaned_transcript: str
    optimized_text: str
    transformations: list[str] = Field(default_factory=list)


class ContentClassification(StrictModel):
    content_type: ContentType
    confidence: float = Field(ge=0, le=1)
    evidence: list[str] = Field(default_factory=list)


class AnalysisItem(StrictModel):
    status: AnalysisStatus
    conclusion: str = ""
    evidence: list[str] = Field(default_factory=list)


class SevenDimensionAnalysis(StrictModel):
    dimensions: dict[str, AnalysisItem]

    @field_validator("dimensions")
    @classmethod
    def require_all_dimensions(
        cls, dimensions: dict[str, AnalysisItem]
    ) -> dict[str, AnalysisItem]:
        required = {"hook", "structure", "value", "proof", "cta", "emotion", "tags"}
        if set(dimensions) != required:
            raise ValueError("dimensions must contain exactly the seven required keys")
        return dimensions


class ProcessingAttempt(StrictModel):
    stage: ProcessingStage
    method: str = Field(min_length=1)
    attempt: int = Field(ge=1)
    status: Status
    error_code: ErrorCode | None = None
    message: str | None = None


class VideoResult(StrictModel):
    ref: VideoRef
    status: Status
    metadata: VideoMetadata | None = None
    transcript: TranscriptArtifact | None = None
    processed_text: ProcessedText | None = None
    classification: ContentClassification | None = None
    analysis: SevenDimensionAnalysis | None = None
    attempts: list[ProcessingAttempt] = Field(default_factory=list)
    error: PipelineError | None = None

    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)


class BatchManifest(StrictModel):
    total: int = Field(ge=0)
    succeeded: int = Field(ge=0)
    failed: int = Field(ge=0)
    results: list[VideoResult] = Field(default_factory=list)
    output_files: list[str] = Field(default_factory=list)
