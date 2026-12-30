"""Exercise the template and the status command in separate processes on a new disk queue."""

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "invoices" / "template"


class ShellStatus(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(TEMPLATE / "{{ package_name }}", self.root / "late_reports",
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(TEMPLATE / "sample.json", self.root / "sample.json")
        shutil.copyfile(HERE / "report_status.py", self.root / "report_status.py")
        self.queue = self.root / "reports.sqlite"

    def command(self, *args, code=0):
        proc = subprocess.run(
            [sys.executable, "-EsB", *args], cwd=self.root, capture_output=True, text=True,
            env={**os.environ, "NO_COLOR": "1", "TERM": "dumb"}, timeout=15,
        )
        self.assertEqual(proc.returncode, code, proc.stderr)
        return proc.stdout.strip()

    def status(self, code, expected):
        before = self.queue.read_bytes() if self.queue.exists() else None
        output = self.command("report_status.py", "november", "sample.json", code=code)
        self.assertEqual(output, expected)
        self.assertEqual(self.queue.read_bytes() if self.queue.exists() else None, before)

    def test_after_lost_reply(self):
        request = ("november", "sample.json")
        self.status(1, "unconfirmed")
        self.command("-m", "late_reports", "init")
        self.status(1, "unconfirmed")
        self.command("-m", "late_reports", "save", *request)
        self.status(3, "pending")
        self.command("-m", "late_reports", "work", *request)
        self.status(0, "ready: minimumInvoices=2")
        (self.root / "sample.json").write_text('{"payment": 125, "invoices": [125]}')
        self.status(1, "unconfirmed")

    def test_completed_without_a_match(self):
        (self.root / "sample.json").write_text('{"payment": 125, "invoices": [100]}')
        self.command("-m", "late_reports", "init")
        for action in ("save", "work"):
            self.command("-m", "late_reports", action, "november", "sample.json")
        self.status(0, "ready: no exact match")
        model = self.root / "late_reports" / "calculation.py"
        model.write_bytes(model.read_bytes() + b"\n# Changed revision\n")
        self.status(1, "unconfirmed")


if __name__ == "__main__":
    unittest.main()
