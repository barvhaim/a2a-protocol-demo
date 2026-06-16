"""Pretty terminal printing for the live demo.

Each banner ── DISCOVER ── / ── REQUEST ── / ── RESPONSE ── / ── PLAN ──
acts as a slide marker so students can follow the protocol exchange.
"""

from typing import Any

from google.protobuf.json_format import MessageToDict
from google.protobuf.message import Message as ProtoMessage
from rich.console import Console
from rich.json import JSON
from rich.panel import Panel
from rich.text import Text

console = Console()

_BANNER_STYLES = {
    "DISCOVER": "bold cyan",
    "REQUEST": "bold yellow",
    "RESPONSE": "bold green",
    "PLAN": "bold magenta",
    "INFO": "bold white",
    "ERROR": "bold red",
}


def _to_dict(payload: Any) -> Any:
    if isinstance(payload, ProtoMessage):
        return MessageToDict(payload, preserving_proto_field_name=True)
    return payload


def banner(label: str) -> None:
    style = _BANNER_STYLES.get(label, "bold white")
    console.print()
    console.rule(Text(f" {label} ", style=style), style=style)


def log_step(label: str, payload: Any, *, hint: str | None = None) -> None:
    banner(label)
    if hint:
        console.print(Text(hint, style="italic dim"))
    data = _to_dict(payload)
    if isinstance(data, (dict, list)):
        console.print(JSON.from_data(data))
    else:
        console.print(data)


def info(text: str) -> None:
    console.print(Text(text, style="dim"))


def success(text: str) -> None:
    console.print(Panel(text, style="bold green", border_style="green"))


def error(text: str) -> None:
    console.print(Panel(text, style="bold red", border_style="red"))
