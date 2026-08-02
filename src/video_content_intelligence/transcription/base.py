"""Common contract for providers of verified transcript evidence."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable

from ..models import TranscriptArtifact


@runtime_checkable
class TranscriptProvider(Protocol):
    """Acquires only source-backed transcript artifacts, or no result."""

    def acquire(self, context: Mapping[str, object]) -> TranscriptArtifact | None:
        """Return a verified transcript artifact when this provider applies."""
