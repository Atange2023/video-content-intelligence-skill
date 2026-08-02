# ruff: noqa: E501
"""Optional injected LLM adapter that validates, rather than invents, analysis."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

from pydantic import ValidationError

from video_content_intelligence.models import SevenDimensionAnalysis

from .rules import SourceBackedAnalysis

Completion = Callable[..., Mapping[str, Any] | str]


class OpenAICompatibleAnalyzer:
    """Validate an injected completion; this class never creates a network client."""

    def __init__(self, complete: Completion):
        self._complete = complete

    def analyze(self, source_text: str) -> SourceBackedAnalysis:
        response = self._complete(source_text=source_text, prompt="seven_dimensions")
        if isinstance(response, str):
            try:
                response = json.loads(response)
            except json.JSONDecodeError as error:
                raise ValueError("completion must return JSON") from error
        try:
            validated = SevenDimensionAnalysis.model_validate(response)
        except ValidationError as error:
            raise ValueError(
                "completion does not match seven-dimension schema"
            ) from error
        return SourceBackedAnalysis(
            source_text=source_text,
            dimensions=validated.dimensions,
        )
