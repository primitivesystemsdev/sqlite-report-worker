# /// script
# requires-python = ">=3.11"
# dependencies = ["cyclopts==5.3.0"]
# ///
"""Check one request in an existing late-reports project generated from v1.0.0."""

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from cyclopts import App

from late_reports.__main__ import checked, read_batch
from late_reports.jobs import Conflict

app = App()


@dataclass(frozen=True)
class Status:
    message: str
    code: int

    def __rich__(self) -> str:
        return self.message

    def __cyclopts_returncode__(self) -> int:
        return self.code


@app.default
def check(key: str, batch_file: Path) -> Status:
    """Read the saved report. Exit 0 when ready, 3 when pending, 1 if unconfirmed."""
    unknown = Status("unconfirmed", 1)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key):
        return unknown
    try:
        batch = read_batch(batch_file)
        # The generated checker verifies both the batch and the calculation.
        # It raises SystemExit for a missing request.
        receipt = checked(key, batch)
    except (Conflict, OSError, RecursionError, sqlite3.Error, SystemExit, ValueError):
        return unknown
    if receipt["state"] == "pending":
        return Status("pending", 3)
    result = receipt.get("result")
    if (receipt["state"] != "succeeded" or type(result) is not dict
            or set(result) != {"minimumInvoices"}):
        return unknown
    count = result["minimumInvoices"]
    if count is None:
        return Status("ready: no exact match", 0)
    if type(count) is int and 1 <= count <= len(batch["invoices"]):
        return Status(f"ready: minimumInvoices={count}", 0)
    return unknown


if __name__ == "__main__":
    app()
