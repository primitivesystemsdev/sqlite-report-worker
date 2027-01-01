"""Run from a fresh sales trial. All identities, permissions and amounts are synthetic."""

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
from pydantic import BaseModel, ConfigDict, Field

from sales_jobs.jobs import Conflict, Jobs, encode
from sales_jobs.routes import reports

OWNER, KEY = 7, "may-net"
URL = f"/api/reports/{KEY}"


class Sales(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    cents: list[int] = Field(min_length=1, max_length=100)


def sales_batch(app, owner, month):
    entries = app.execute("""
        SELECT cents FROM ledger WHERE owner=? AND month=? ORDER BY entry LIMIT 101
    """, (owner, month))
    return Sales(cents=[row[0] for row in entries]).model_dump()


def approval(book, owner, key):
    # The app keeps the exact signed amounts it approved, separate from the queue.
    with closing(sqlite3.connect(book.as_uri() + "?mode=ro", uri=True)) as app:
        return app.execute("""
            SELECT revision, payload FROM approvals WHERE owner=? AND name=?
        """, (owner, key)).fetchone()


def finish(book, queue, owner, key):
    original = approval(book, owner, key)
    if original is None:
        raise RuntimeError("Missing the original approval.")
    revision, payload = original
    if not Jobs(queue).work_approved(owner, key, revision, json.loads(payload)):
        raise RuntimeError("Already saved. Check the receipt.")


def client(book, queue, owner):
    def approved(user, key, revision, batch):
        return approval(book, user, key) == (revision, encode(batch))

    api = FastAPI()
    api.include_router(
        reports(queue, lambda: owner, approved, batch_model=Sales), prefix="/api",
    )
    return AsyncClient(transport=ASGITransport(app=api), base_url="http://test")


class FirstSales(unittest.TestCase):
    def test_refund_after_approval(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            asyncio.run(self.try_report(root))

    async def try_report(self, root):
        book, queue = root / "shop.sqlite", root / "reports.sqlite"
        Jobs(queue).init()
        # In the trial the operator has reviewed this exact file before running.
        code = Path(__file__).with_name("sales_jobs") / "calculation.py"
        revision = hashlib.sha256(code.read_bytes()).hexdigest()
        with closing(sqlite3.connect(book, isolation_level=None)) as app:
            app.executescript("""
                CREATE TABLE ledger(entry INTEGER PRIMARY KEY, owner, month, cents);
                INSERT INTO ledger VALUES (1,7,'2026-05',1700), (2,7,'2026-05',-500),
                    (3,7,'2026-05',2300), (4,8,'2026-05',100), (5,7,'2026-06',200);
                CREATE TABLE approvals(owner, name, revision, payload, PRIMARY KEY(owner,name));
            """)
            batch = sales_batch(app, OWNER, "2026-05")
            self.assertEqual(batch, {"cents": [1700, -500, 2300]})
            app.execute(
                "INSERT INTO approvals VALUES (?,?,?,?)", (OWNER, KEY, revision, encode(batch)),
            )
            async with client(book, queue, OWNER) as api:
                self.assertEqual((await api.post(URL, json=batch)).status_code, 202)
            # Discard the reply. The shop then increases the refund from 500 to 900 cents.
            app.execute("UPDATE ledger SET cents=-900 WHERE entry=2")
            changed = sales_batch(app, OWNER, "2026-05")
            self.assertEqual(sum(changed["cents"]), 3100)

        saved_revision, payload = approval(book, OWNER, KEY)
        pending = dict(id=KEY, state="pending", revision=saved_revision,
                       inputSha256=hashlib.sha256(payload.encode()).hexdigest())
        async with client(book, queue, OWNER) as api:
            recovered = await api.get(URL)
            self.assertEqual(recovered.status_code, 200)
            self.assertEqual(recovered.json(), pending)
            # A correction needs its own approval. This negative test cannot replace the saved job.
            self.assertEqual((await api.post(URL, json=changed)).status_code, 403)
        async with client(book, queue, 8) as api:
            self.assertEqual((await api.get(URL)).status_code, 404)

        # A different file can have the same owner, ID and code but different inputs.
        other = root / "other.sqlite"
        wrong = Jobs(other)
        wrong.init()
        before = wrong.submit(OWNER, KEY, changed)
        with self.assertRaises(Conflict):
            finish(book, other, OWNER, KEY)
        self.assertEqual(wrong.read(OWNER, KEY), before)

        worker = multiprocessing.get_context("spawn").Process(
            target=finish, args=(book, queue, OWNER, KEY),
        )
        worker.start()
        await asyncio.to_thread(worker.join, 15)
        if worker.is_alive():
            worker.kill()
            worker.join()
            self.fail("Timed out waiting for the sales total.")
        self.assertEqual(worker.exitcode, 0)
        async with client(book, queue, OWNER) as api:
            saved = await api.get(URL)
            self.assertEqual(saved.status_code, 200)
            expected = {**pending, "state": "succeeded", "result": {"netCents": 3500}}
            self.assertEqual(encode(saved.json()), encode(expected))
        print("Approved total was 3500 cents. Current rows total 3100. Other queue still pending.")


if __name__ == "__main__":
    unittest.main()
