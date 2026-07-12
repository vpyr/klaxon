"""Delivery pipeline: retry with backoff, then dead-letter."""
from __future__ import annotations

import asyncio

from .channels.base import Channel
from .models import Alert
from .storage import Storage


class DeliveryPipeline:
    def __init__(self, storage: Storage, max_attempts: int = 3,
                 base_backoff: float = 0.5):
        self.storage = storage
        self.max_attempts = max_attempts
        self.base_backoff = base_backoff

    async def deliver(self, alert: Alert, channel: Channel) -> bool:
        """Try to deliver, retrying with exponential backoff. Dead-letter on
        exhaustion. Returns True if delivered."""
        last_error = ""
        for attempt in range(1, self.max_attempts + 1):
            try:
                await channel.send(alert)
                self.storage.record_history(alert, channel.name, delivered=True)
                return True
            except Exception as exc:  # noqa: BLE001, channel errors are opaque
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt < self.max_attempts:
                    await asyncio.sleep(self.base_backoff * (2 ** (attempt - 1)))
        self.storage.record_history(alert, channel.name, delivered=False)
        self.storage.dead_letter(alert, channel.name, last_error)
        return False
