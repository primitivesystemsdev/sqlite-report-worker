"""Manual pickup for one operator in an editable CLI Starter project."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Never

import typer

if TYPE_CHECKING:
    from .jobs import Jobs

commands = typer.Typer(help="Match a payment to invoices in cents.", no_args_is_help=True)
ROOT = Path(__file__).resolve().parents[3]
OWNER = 1  # One local operator.


def _stop(message: str) -> Never:
    typer.echo(message, err=True)
    raise typer.Exit(1)


def _queue() -> Jobs:
    if Path.cwd() != ROOT:
        _stop("Run from the original project root with uv run.")
    try:
        from .jobs import Jobs
    except OSError:
        _stop("Restore the original calculation before opening the queue.")
    return Jobs(ROOT / "invoice-reports.sqlite")


@commands.command()
def init() -> None:
    """Create a private queue once in a new project."""
    queue = _queue()
    if any(ROOT.glob("invoice-reports.sqlite*")):
        _stop("Keep the existing files together. Check the original report.")
    try:
        queue.init()
    except (OSError, sqlite3.Error):
        _stop("Could not initialize the queue. Check the original directory and files.")
    typer.echo("Created invoice-reports.sqlite")


def _checked(queue: Jobs, key: str, digest: str) -> Mapping[str, object]:
    row: Mapping[str, object] | None = queue.read(OWNER, key)
    if row is None:
        _stop("No such report. Check the original project and ID.")
    if row["inputSha256"] != digest or row["revision"] != queue.revision:
        _stop("Use the original input and calculation for this ID.")
    return row


def _report(action: str, key: str, payment: int, invoices: list[int]) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key):
        _stop("Use 1 to 64 letters, digits, underscores or hyphens for the ID.")
    if not 1 <= len(invoices) <= 100 or not all(1 <= x <= 250_000 for x in [payment, *invoices]):
        _stop("Use 1 to 100 invoices and amounts between 1 and 250000 cents.")

    queue = _queue()

    from .jobs import Conflict, encode

    batch = {"payment": payment, "invoices": invoices}
    try:
        if action == "save":
            receipt = queue.submit(OWNER, key, batch)
        else:
            digest = hashlib.sha256(encode(batch).encode()).hexdigest()
            receipt = _checked(queue, key, digest)
            if action == "work" and receipt["state"] == "pending":
                queue.work_request(OWNER, key)
                receipt = _checked(queue, key, digest)
    except typer.Exit:
        raise
    except Conflict:
        _stop("Use the original input and calculation for this ID.")
    except (OSError, sqlite3.Error, RuntimeError, ValueError):
        _stop("Check the original queue and calculation before retrying. Do not reinitialize.")
    typer.echo(json.dumps(receipt))


@commands.command()
def save(key: str, payment: int, invoices: list[int]) -> None:
    """Save a request without calculating. Give the payment and each invoice in cents."""
    _report("save", key, payment, invoices)


@commands.command()
def check(key: str, payment: int, invoices: list[int]) -> None:
    """Read the receipt for this ID and the original amounts without running a worker."""
    _report("check", key, payment, invoices)


@commands.command()
def work(key: str, payment: int, invoices: list[int]) -> None:
    """Run only this matching pending request or return its saved answer."""
    _report("work", key, payment, invoices)
