from datetime import datetime, timezone

from alert_engine.models import Event, Operator, Rule
from alert_engine.rules import evaluate, in_quiet_hours, matches_source


def _event(value, key="k", source="s"):
    return Event(source=source, key=key, value=value)


def _rule(op, threshold, **kw):
    return Rule(id="r", source="s", operator=op, threshold=threshold, **kw)


def test_numeric_operators():
    assert evaluate(_rule(Operator.GT, 100), _event(150))
    assert not evaluate(_rule(Operator.GT, 100), _event(50))
    assert evaluate(_rule(Operator.LT, 100), _event(50))
    assert evaluate(_rule(Operator.GTE, 100), _event(100))
    assert evaluate(_rule(Operator.LTE, 100), _event(100))
    assert evaluate(_rule(Operator.EQ, 100), _event(100))
    assert evaluate(_rule(Operator.NE, 100), _event(101))


def test_contains_operator_is_case_insensitive():
    assert evaluate(_rule(Operator.CONTAINS, "Error"), _event("internal error"))
    assert not evaluate(_rule(Operator.CONTAINS, "ok"), _event("failure"))


def test_changed_by_pct_needs_previous():
    rule = _rule(Operator.CHANGED_BY_PCT, 10)
    assert not evaluate(rule, _event(110), previous=None)
    assert evaluate(rule, _event(110), previous=100)      # +10%
    assert evaluate(rule, _event(80), previous=100)       # -20%
    assert not evaluate(rule, _event(105), previous=100)  # +5% < 10%


def test_non_numeric_value_never_fires_numeric_rule():
    assert not evaluate(_rule(Operator.GT, 100), _event("not-a-number"))


def test_quiet_hours_wrapping_midnight():
    rule = _rule(Operator.GT, 0, quiet_hours=(22, 7))
    night = datetime(2026, 7, 12, 23, 0, tzinfo=timezone.utc)
    day = datetime(2026, 7, 12, 12, 0, tzinfo=timezone.utc)
    assert in_quiet_hours(rule, night)
    assert not in_quiet_hours(rule, day)


def test_quiet_hours_same_day_window():
    rule = _rule(Operator.GT, 0, quiet_hours=(9, 17))
    assert in_quiet_hours(rule, datetime(2026, 7, 12, 10, tzinfo=timezone.utc))
    assert not in_quiet_hours(rule, datetime(2026, 7, 12, 20, tzinfo=timezone.utc))


def test_matches_source_respects_key_filter():
    rule = _rule(Operator.GT, 0, key="only-this")
    assert matches_source(rule, _event(1, key="only-this"))
    assert not matches_source(rule, _event(1, key="other"))
    assert not matches_source(rule, _event(1, source="different"))
