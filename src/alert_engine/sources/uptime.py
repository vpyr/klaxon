"""Uptime source: measures HTTP status/latency for configured URLs."""
from __future__ import annotations

import time

import httpx

from ..models import Event


class UptimeSource:
    name = "uptime"

    def __init__(self, urls: list[str], timeout: float = 10.0):
        self.urls = urls
        self.timeout = timeout

    async def poll(self) -> list[Event]:
        events: list[Event] = []
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            for url in self.urls:
                start = time.perf_counter()
                try:
                    resp = await client.get(url)
                    status = resp.status_code
                    latency_ms = (time.perf_counter() - start) * 1000
                except httpx.HTTPError as exc:
                    status = 0
                    latency_ms = -1.0
                    events.append(Event(source=self.name, key=url, value=0,
                                        data={"error": str(exc), "up": False}))
                    continue
                events.append(Event(
                    source=self.name, key=url, value=status,
                    data={"latency_ms": round(latency_ms, 1),
                          "up": 200 <= status < 400},
                ))
        return events
