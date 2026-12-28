"""Single-operator example. Keep the queue beside the project on private local disk."""

import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path

from .jobs import Conflict, Jobs, encode

OWNER = 1  # One local operator. A web app must use its authenticated user instead.
QUEUE = Jobs(Path(__file__).resolve().parents[1] / "reports.sqlite")


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def read_batch(path):
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
    if type(data) is not dict or set(data) != {"payment", "invoices"}:
        raise ValueError
    invoices = data["invoices"]
    if type(invoices) is not list or not 1 <= len(invoices) <= 100:
        raise ValueError
    for cents in [data["payment"], *invoices]:
        if type(cents) is not int or not 1 <= cents <= 250_000:
            raise ValueError
    return data


def checked(key, batch):
    receipt = QUEUE.read(OWNER, key)
    if receipt is None:
        raise SystemExit("Request missing. Check the original project, database and ID.")
    digest = hashlib.sha256(encode(batch).encode()).hexdigest()
    if receipt["inputSha256"] != digest or receipt["revision"] != QUEUE.revision:
        raise Conflict
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("init", help="create the queue once in this project")
    for name in ("save", "check", "work"):
        cmd = actions.add_parser(name)
        cmd.add_argument("id")
        cmd.add_argument("batch", type=Path)
    args = parser.parse_args()
    if args.action == "init":
        QUEUE.init()
        print("Created reports.sqlite")
        return
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", args.id):
        parser.error("Use 1 to 64 letters, digits, underscores or hyphens.")
    batch = read_batch(args.batch)
    if args.action == "save":
        receipt = QUEUE.submit(OWNER, args.id, batch)
    else:
        receipt = checked(args.id, batch)
        if args.action == "work" and receipt["state"] == "pending":
            QUEUE.work_request(OWNER, args.id)
            receipt = checked(args.id, batch)
    print(json.dumps(receipt))


if __name__ == "__main__":
    try:
        main()
    except FileExistsError:
        raise SystemExit("Queue already exists. Keep it and check your original request.") from None
    except Conflict:
        raise SystemExit("Restore the original input and calculation for this ID.") from None
    except (ValueError, RecursionError):
        raise SystemExit("Check the batch format and the limits in README.md.") from None
    except (OSError, sqlite3.Error, RuntimeError):
        raise SystemExit("Check the original files and queue before retrying. Do not reinitialize.") from None
