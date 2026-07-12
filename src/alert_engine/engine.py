"""The polling + evaluation + delivery orchestration core."""
from __future__ import annotations

import asyncio

from . import rules as rule_logic
from .channels.base import Channel
from .delivery import DeliveryPipeline
from .models import Rule
from .sources.base import Source
from .storage import Storage


class AlertEngine:
    def __init__(self, storage: Storage, rules: list[Rule],
                 sources: list[Source], channels: dict[str, Channel]):
        self.storage = storage
        self.rules = rules
        self.sources = sources
        self.channels = channels
        self.pipeline = DeliveryPipeline(storage)

    async def run_once(self) -> int:
        """Poll every source once, evaluate rules, deliver alerts.

        Returns the number of alerts delivered. Idempotent within a cooldown
        window thanks to fingerprint dedup.
        """
        delivered = 0
        results = await asyncio.gather(
            *(self._safe_poll(s) for s in self.sources)
        )
        for source, events in zip(self.sources, results):
            for event in events:
                previous = None
                num = _as_float(event.value)
                for rule in self.rules:
                    if not rule_logic.matches_source(rule, event):
                        continue
                    if rule_logic.in_quiet_hours(rule, event.at):
                        continue
                    if rule.operator.value == "changed_by_pct":
                        previous = self.storage.get_last_value(source.name, event.key)
                    if not rule_logic.evaluate(rule, event, previous):
                        continue
                    alert = rule_logic.build_alert(rule, event)
                    fp = alert.fingerprint(rule.cooldown_seconds)
                    if self.storage.already_sent(fp):
                        continue
                    if await self._deliver(rule, alert):
                        delivered += 1
                    self.storage.mark_sent(alert, fp)
                if num is not None:
                    self.storage.set_last_value(source.name, event.key, num)
        return delivered

    async def run_forever(self, interval_seconds: int = 60) -> None:
        while True:
            await self.run_once()
            await asyncio.sleep(interval_seconds)

    async def _deliver(self, rule: Rule, alert) -> bool:
        ok = False
        targets = rule.channels or list(self.channels)
        for ch_name in targets:
            channel = self.channels.get(ch_name)
            if channel is None:
                continue
            if await self.pipeline.deliver(alert, channel):
                ok = True
        return ok

    async def _safe_poll(self, source: Source):
        try:
            return await source.poll()
        except Exception:  # noqa: BLE001, one bad source must not stop the rest
            return []


def _as_float(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None
