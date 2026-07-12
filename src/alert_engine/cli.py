"""Command-line interface."""
from __future__ import annotations

import asyncio

import typer
from rich.console import Console
from rich.table import Table

from .config import build_channels, build_sources, load_rules
from .engine import AlertEngine
from .storage import Storage

app = typer.Typer(help="Pluggable async alerting engine.", no_args_is_help=True)
console = Console()


def _build(config: str, db: str) -> AlertEngine:
    return AlertEngine(
        storage=Storage(db),
        rules=load_rules(config),
        sources=build_sources(config),
        channels=build_channels(config),
    )


@app.command()
def run(config: str = "config.yaml", db: str = "alert_engine.db"):
    """Poll every source once and deliver any triggered alerts."""
    engine = _build(config, db)
    n = asyncio.run(engine.run_once())
    console.print(f"[green]Done.[/] Delivered {n} alert(s).")


@app.command()
def watch(config: str = "config.yaml", db: str = "alert_engine.db",
          interval: int = 60):
    """Poll continuously on an interval."""
    engine = _build(config, db)
    console.print(f"[cyan]Watching every {interval}s. Ctrl-C to stop.[/]")
    try:
        asyncio.run(engine.run_forever(interval))
    except KeyboardInterrupt:
        console.print("stopped.")


@app.command()
def history(db: str = "alert_engine.db", limit: int = 20):
    """Show recent alert deliveries."""
    rows = Storage(db).history(limit)
    table = Table("at", "rule", "key", "channel", "delivered")
    for r in rows:
        table.add_row(r["at"], r["rule_id"], r["key"], r["channel"],
                      "yes" if r["delivered"] else "NO")
    console.print(table)


@app.command("dead-letter")
def dead_letter(db: str = "alert_engine.db"):
    """List failed deliveries parked in the dead-letter store."""
    rows = Storage(db).dead_letters()
    if not rows:
        console.print("[green]Dead-letter queue is empty.[/]")
        return
    table = Table("at", "rule", "channel", "error")
    for r in rows:
        table.add_row(r["at"], r["rule_id"], r["channel"], r["error"])
    console.print(table)


if __name__ == "__main__":
    app()
