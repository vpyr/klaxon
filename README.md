# Klaxon

Klaxon polls data sources, evaluates rules, and sends alerts through pluggable channels. It keeps delivery history in SQLite, suppresses duplicate alerts during a configurable cooldown, retries failed sends, and records exhausted deliveries for inspection.

The included uptime source and console channel make the full workflow runnable without external services.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp config.example.yaml config.yaml

alert-engine run
alert-engine watch --interval 60
alert-engine history
alert-engine dead-letter
```

Edit `config.yaml` to choose sources, rules, cooldowns, quiet hours, and delivery channels.

## Processing flow

```text
source.poll()
    -> Event
    -> rule evaluation
    -> Alert
    -> cooldown check
    -> delivery with retry
    -> channel or dead-letter record
```

The main interfaces are small on purpose:

- Sources implement `poll() -> list[Event]`.
- Rules compare event values with operators such as `gt`, `lte`, `contains`, and `changed_by_pct`.
- Channels implement `send(alert)`.
- SQLite stores delivery history, cooldown state, and failed alerts.

Klaxon includes an HTTP uptime source plus console and SMTP channels. New integrations can use the base classes in `sources/base.py` and `channels/base.py`.

## Delivery behavior

Each alert has a stable fingerprint. The engine combines that fingerprint with the rule cooldown to prevent repeated notifications for the same condition. Failed channel calls use exponential backoff. Once retries are exhausted, the alert remains available through `alert-engine dead-letter`.

## Tests

```bash
pytest -q
```

The 13 tests cover rule operators, cooldown behavior, duplicate suppression, retry handling, delivery history, and dead-letter storage.

## Project layout

```text
src/alert_engine/
  sources/      polling interfaces and uptime source
  channels/     delivery interfaces, console, and SMTP
  rules.py      rule evaluation
  engine.py     polling and alert orchestration
  delivery.py   retries and dead-letter handling
  storage.py    SQLite persistence
tests/          behavior-focused test suite
```
