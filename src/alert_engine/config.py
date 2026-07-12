"""Load rules and source/channel wiring from a YAML file."""
from __future__ import annotations

from pathlib import Path

import yaml

from .channels.console import ConsoleChannel
from .channels.email import EmailChannel
from .models import Rule
from .sources.uptime import UptimeSource


def load_rules(path: str | Path) -> list[Rule]:
    data = yaml.safe_load(Path(path).read_text())
    return [Rule(**r) for r in data.get("rules", [])]


def build_sources(path: str | Path) -> list:
    """Instantiate sources from the `sources` section of the config."""
    data = yaml.safe_load(Path(path).read_text())
    sources = []
    for spec in data.get("sources", []):
        kind = spec["type"]
        if kind == "uptime":
            sources.append(UptimeSource(urls=spec["urls"],
                                        timeout=spec.get("timeout", 10.0)))
        else:
            raise ValueError(f"Unknown source type: {kind!r}")
    return sources


def build_channels(path: str | Path) -> dict:
    """Instantiate channels. Console is always available for demos."""
    data = yaml.safe_load(Path(path).read_text())
    channels: dict = {"console": ConsoleChannel()}
    for spec in data.get("channels", []):
        if spec["type"] == "email":
            channels["email"] = EmailChannel(
                host=spec["host"], port=spec["port"], user=spec["user"],
                password=spec["password"], sender=spec["sender"],
                recipients=spec["recipients"],
            )
    return channels
