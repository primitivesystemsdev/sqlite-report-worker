"""Lose a 202 and run only the selected owner's report. Synthetic data only."""

import asyncio
import hashlib
import json
import multiprocessing
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from report_jobs.calculation import calculate
from report_jobs.jobs import Jobs, encode
from report_jobs.routes import reports

# The operator selected this approval before the POST. A receipt omits the owner.
OWNER = 1
KEY = "november"
BATCH = {"payment": 125, "invoices": [50, 75, 200]}
REVISION = "c30f883cd0d825adebbfa73f635be3e89ac3d5fa3bfb42c727e70d6f8bd30407"
URL = f"/api/reports/{KEY}"
PENDING = {
    "id": KEY, "state": "pending", "revision": REVISION,
    "inputSha256": hashlib.sha256(encode(BATCH).encode()).hexdigest(),
}


def invoice_batch(db, owner, month, payment):
    rows = db.execute("""
        SELECT cents FROM invoices
        WHERE owner_id = ? AND month = ?
        ORDER BY invoice_id LIMIT 101
    """, (owner, month))
    invoices = [cents for (cents,) in rows]
    if not 1 <= len(invoices) <= 100 or not all(
        type(x) is int and 1 <= x <= 250_000 for x in [payment, *invoices]
    ):
        raise ValueError("Use 1 to 100 invoices and amounts from 1 to 250000 cents.")
    return {"payment": payment, "invoices": invoices}


def client(path, owner, grants=()):
    # Synthetic identities and grants. Never mount this test app on a server.
    def approved(user, key, revision, batch):
        return (user, key, revision, batch) in grants

    app = FastAPI()
    app.include_router(reports(path, lambda: owner, approved), prefix="/api")
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def send_once(path, batch):
    async def post():
        async with client(path, OWNER, [(OWNER, KEY, REVISION, BATCH)]) as api:
            reply = await api.post(URL, json=batch)
            if reply.status_code != 202:
                raise RuntimeError(f"Expected 202, got {reply.status_code}")

    asyncio.run(post())  # Exit without passing a receipt back to the caller.


def run_approved(path):
    jobs = Jobs(path)
    if jobs.revision != REVISION or jobs.read(OWNER, KEY) != PENDING:
        raise RuntimeError("Check the original approval, release and queue.")
    if not jobs.work_request(OWNER, KEY):
        raise RuntimeError("No result saved. Check the original receipt.")


class FirstPost(unittest.TestCase):
    async def run_process(self, target, *args):
        process = multiprocessing.get_context("spawn").Process(target=target, args=args)
        process.start()
        await asyncio.to_thread(process.join, 15)
        if process.is_alive():
            process.kill()
            process.join()
            self.fail(f"Timed out waiting for {target.__name__}")
        self.assertEqual(process.exitcode, 0, target.__name__)

    async def check_receipt(self, path, owner, expected):
        async with client(path, owner) as api:  # No new approval.
            reply = await api.get(URL)
            self.assertEqual(reply.status_code, 200)
            receipt = reply.json()
            self.assertEqual(receipt, expected)
            return receipt

    def test_lost_reply(self):
        asyncio.run(self.recover_report())

    async def recover_report(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "web.sqlite"
            Jobs(path).init()

            # FIFO would pick owner 2. Even the input digest is identical.
            async with client(path, 2, [(2, KEY, REVISION, BATCH)]) as earlier:
                first = await earlier.post(URL, json=BATCH)
                self.assertEqual(first.status_code, 202)
                self.assertEqual(first.json(), PENDING)

            with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
                db.execute("""
                    CREATE TABLE invoices (
                        invoice_id INTEGER UNIQUE NOT NULL, owner_id INTEGER, month TEXT, cents INTEGER
                    )
                """)
                db.executemany("INSERT INTO invoices VALUES (?, ?, ?, ?)", [
                    (3, 1, "2026-11", 200), (1, 1, "2026-11", 50), (2, 1, "2026-11", 75),
                    (4, 2, "2026-11", 125), (5, 1, "2026-10", 125),
                ])
                batch = invoice_batch(db, OWNER, "2026-11", 125)
                self.assertEqual(batch, BATCH)
                await self.run_process(send_once, path, batch)
                db.execute("UPDATE invoices SET cents = 125 WHERE invoice_id = 3")
                changed = invoice_batch(db, OWNER, "2026-11", 125)
                self.assertEqual(calculate(changed), {"minimumInvoices": 1})
                self.assertNotEqual(hashlib.sha256(encode(changed).encode()).hexdigest(), PENDING["inputSha256"])
            print("Owner 1's POST returned 202. The sender exited.", flush=True)

            before = path.read_bytes()
            async with client(path, 3) as other:
                self.assertEqual((await other.get(URL)).status_code, 404)
            await self.check_receipt(path, OWNER, PENDING)
            self.assertEqual(path.read_bytes(), before)
            print("Owner 3 got 404. Owner 1 recovered the pending request.", flush=True)

            await self.run_process(run_approved, path)
            saved = await self.check_receipt(path, OWNER, {
                **PENDING, "state": "succeeded", "result": {"minimumInvoices": 2},
            })
            await self.check_receipt(path, 2, PENDING)
            print("Edited invoices would give 1. Owner 1 got", json.dumps(saved["result"]), flush=True)
            print("Owner 2's earlier request is still pending.", flush=True)


if __name__ == "__main__":
    unittest.main()
