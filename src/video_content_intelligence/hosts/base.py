"""Host-side capability declarations."""

from __future__ import annotations

from ..models import CapabilityStatus, Platform


class HostCapabilityProvider:
    """Describes which platform fixtures a host intentionally supports."""

    def __init__(self, host_name: str) -> None:
        self.host_name = host_name

    def status_for(self, platform: Platform) -> CapabilityStatus:
        if platform is Platform.DOUYIN:
            return CapabilityStatus.AVAILABLE
        return CapabilityStatus.UNAVAILABLE
