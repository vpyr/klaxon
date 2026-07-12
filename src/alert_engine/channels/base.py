"""Channel protocol for delivery destinations."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..models import Alert


@runtime_checkable
class Channel(Protocol):
    name: str

    async def send(self, alert: Alert) -> None:
        """Deliver the alert. Raise on failure so the pipeline can retry."""
        ...
