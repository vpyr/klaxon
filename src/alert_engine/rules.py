"""Rule evaluation without network or filesystem access."""
from __future__ import annotations

from datetime import datetime

from .models import Alert, Event, Operator, Rule


def _as_float(v: float | str) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def in_quiet_hours(rule: Rule, at: datetime) -> bool:
    """True if `at` (UTC) falls inside the rule's quiet window."""
    if rule.quiet_hours is None:
        return False
    start, end = rule.quiet_hours
    hour = at.hour
    if start <= end:
        return start <= hour < end
    # window wraps midnight, e.g. (22, 7)
    return hour >= start or hour < end


def evaluate(rule: Rule, event: Event, previous: float | None = None) -> bool:
    """Return True if the event satisfies the rule's condition.

    `previous` is the last numeric value seen for this key; required only for
    CHANGED_BY_PCT.
    """
    op = rule.operator

    if op is Operator.CONTAINS:
        return str(rule.threshold).lower() in str(event.value).lower()

    val = _as_float(event.value)
    thr = _as_float(rule.threshold)

    if op is Operator.CHANGED_BY_PCT:
        if val is None or previous in (None, 0):
            return False
        pct = abs(val - previous) / abs(previous) * 100.0
        return thr is not None and pct >= thr

    if val is None or thr is None:
        return False

    return {
        Operator.GT: val > thr,
        Operator.LT: val < thr,
        Operator.GTE: val >= thr,
        Operator.LTE: val <= thr,
        Operator.EQ: val == thr,
        Operator.NE: val != thr,
    }[op]


def build_alert(rule: Rule, event: Event) -> Alert:
    msg = (
        f"[{rule.id}] {event.source}/{event.key}: value {event.value} "
        f"{rule.operator.value} {rule.threshold}"
    )
    return Alert(
        rule_id=rule.id,
        source=event.source,
        key=event.key,
        message=msg,
        value=event.value,
        at=event.at,
    )


def matches_source(rule: Rule, event: Event) -> bool:
    if rule.source != event.source:
        return False
    return rule.key is None or rule.key == event.key
