"""Core domain models shared across the engine."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Operator(str, Enum):
    GT = "gt"
    LT = "lt"
    GTE = "gte"
    LTE = "lte"
    EQ = "eq"
    NE = "ne"
    CONTAINS = "contains"
    CHANGED_BY_PCT = "changed_by_pct"


class Event(BaseModel):
    """A single observation emitted by a source."""

    source: str
    key: str  # what this event is about, e.g. "https://site.com" or "BTC"
    value: float | str
    data: dict[str, Any] = Field(default_factory=dict)
    at: datetime = Field(default_factory=_utcnow)


class Rule(BaseModel):
    """A user-defined condition to evaluate against events from a source."""

    id: str
    source: str
    operator: Operator
    threshold: float | str
    cooldown_seconds: int = 3600
    channels: list[str] = Field(default_factory=list)
    # Optional quiet hours in UTC, e.g. (22, 7) suppresses 22:00-06:59
    quiet_hours: tuple[int, int] | None = None
    # Only evaluate events whose key matches (None = all keys from the source)
    key: str | None = None


class Alert(BaseModel):
    """A fired rule ready for delivery."""

    rule_id: str
    source: str
    key: str
    message: str
    value: float | str
    at: datetime = Field(default_factory=_utcnow)

    def fingerprint(self, window_seconds: int) -> str:
        """Stable id for dedup within a cooldown window."""
        bucket = int(self.at.timestamp()) // max(window_seconds, 1)
        raw = f"{self.rule_id}|{self.key}|{bucket}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]
