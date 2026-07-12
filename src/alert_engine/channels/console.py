"""Console channel for local runs and dry-run output."""
from __future__ import annotations

from rich.console import Console

from ..models import Alert

_console = Console()


class ConsoleChannel:
    name = "console"

    def __init__(self, collector: list[Alert] | None = None):
        # Optional collector lets tests assert what was "sent".
        self.collector = collector

    async def send(self, alert: Alert) -> None:
        _console.print(f"[bold yellow]ALERT[/] {alert.message}")
        if self.collector is not None:
            self.collector.append(alert)
