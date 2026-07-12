import pytest

from alert_engine.engine import AlertEngine
from alert_engine.models import Alert, Event, Operator, Rule
from alert_engine.storage import Storage


class FakeSource:
    name = "fake"

    def __init__(self, events):
        self._events = events

    async def poll(self):
        return self._events


class FlakyChannel:
    """Fails `fail_times` then succeeds; records what it delivers."""
    name = "flaky"

    def __init__(self, fail_times=0):
        self.fail_times = fail_times
        self.delivered: list[Alert] = []

    async def send(self, alert):
        if self.fail_times > 0:
            self.fail_times -= 1
            raise RuntimeError("temporary outage")
        self.delivered.append(alert)


class AlwaysFailChannel:
    name = "flaky"

    async def send(self, alert):
        raise RuntimeError("permanent outage")


@pytest.fixture
def storage(tmp_path):
    return Storage(tmp_path / "test.db")


def _rule(**kw):
    base = dict(id="r", source="fake", operator=Operator.GT, threshold=100,
                cooldown_seconds=3600, channels=["flaky"])
    base.update(kw)
    return Rule(**base)


async def test_fires_and_delivers(storage):
    ch = FlakyChannel()
    engine = AlertEngine(storage, [_rule()],
                         [FakeSource([Event(source="fake", key="k", value=150)])],
                         {"flaky": ch})
    delivered = await engine.run_once()
    assert delivered == 1
    assert len(ch.delivered) == 1


async def test_dedup_suppresses_second_fire(storage):
    ch = FlakyChannel()
    src = FakeSource([Event(source="fake", key="k", value=150)])
    engine = AlertEngine(storage, [_rule()], [src], {"flaky": ch})
    assert await engine.run_once() == 1
    # Same event within cooldown -> no second delivery.
    assert await engine.run_once() == 0
    assert len(ch.delivered) == 1


async def test_retry_then_success(storage):
    ch = FlakyChannel(fail_times=2)  # pipeline allows 3 attempts
    engine = AlertEngine(storage, [_rule()],
                         [FakeSource([Event(source="fake", key="k", value=150)])],
                         {"flaky": ch})
    assert await engine.run_once() == 1
    assert len(ch.delivered) == 1


async def test_exhausted_delivery_goes_to_dead_letter(storage):
    engine = AlertEngine(storage, [_rule()],
                         [FakeSource([Event(source="fake", key="k", value=150)])],
                         {"flaky": AlwaysFailChannel()})
    assert await engine.run_once() == 0
    dl = storage.dead_letters()
    assert len(dl) == 1
    assert "permanent outage" in dl[0]["error"]


async def test_below_threshold_does_not_fire(storage):
    ch = FlakyChannel()
    engine = AlertEngine(storage, [_rule()],
                         [FakeSource([Event(source="fake", key="k", value=50)])],
                         {"flaky": ch})
    assert await engine.run_once() == 0


async def test_bad_source_does_not_stop_engine(storage):
    class Boom:
        name = "boom"
        async def poll(self):
            raise RuntimeError("network down")

    ch = FlakyChannel()
    good = FakeSource([Event(source="fake", key="k", value=150)])
    engine = AlertEngine(storage, [_rule()], [Boom(), good], {"flaky": ch})
    assert await engine.run_once() == 1
