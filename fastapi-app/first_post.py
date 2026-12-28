"""Lose a 202 and run only the selected owner's report. Synthetic data only."""

import asyncio
import hashlib
import json
import multiprocessing
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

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


def client(path, owner, grants=()):
    # Synthetic identities and grants. Never mount this test app on a server.
    def approved(user, key, revision, batch):
        return (user, key, revision, batch) in grants

    app = FastAPI()
    app.include_router(reports(path, lambda: owner, approved), prefix="/api")
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def send_once(path):
    async def post():
        async with client(path, OWNER, [(OWNER, KEY, REVISION, BATCH)]) as api:
            reply = await api.post(URL, json=BATCH)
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
    async def run_process(self, target, path):
        process = multiprocessing.get_context("spawn").Process(target=target, args=(path,))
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

            await self.run_process(send_once, path)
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
            print("Owner 1 got", json.dumps(saved["result"]), flush=True)
            print("Owner 2's earlier request is still pending.", flush=True)


if __name__ == "__main__":
    unittest.main()
