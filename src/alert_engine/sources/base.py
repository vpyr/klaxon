"""Source protocol for monitored inputs."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..models import Event


@runtime_checkable
class Source(Protocol):
    name: str

    async def poll(self) -> list[Event]:
        """Return the current observations. May be empty."""
        ...
