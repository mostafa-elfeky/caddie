"""A case whose only verdicts are BLOCKED has never been run.

BLOCKED means the case could not be exercised. Counting it as "ever run" made
Home claim 168 of 176 cases had been run when 8 of those never had been.
"""
from pathlib import Path
import json
import tempfile
import unittest
from unittest import mock

from caddie.qa import store


def _run(run_id, results):
    return {"id": run_id, "title": run_id, "results": {
        case: {"local": {"status": status, "note": "", "by": "", "at": at}}
        for case, (status, at) in results.items()}}


class EverExecutedTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        patch = mock.patch.object(store, "RUNS", self.dir)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, run):
        (self.dir / f"{run['id']}.json").write_text(json.dumps(run))

    def test_blocked_only_is_not_executed(self):
        self.write(_run("r1", {"QA-A": ("BLOCKED", "2026-09-01T00:00:00Z")}))
        self.write(_run("r2", {"QA-A": ("BLOCKED", "2026-09-02T00:00:00Z")}))
        self.assertFalse(store.was_executed(store.history().get("QA-A")))

    def test_any_real_verdict_counts_even_if_later_blocked(self):
        self.write(_run("r1", {"QA-A": ("FAIL", "2026-09-01T00:00:00Z")}))
        self.write(_run("r2", {"QA-A": ("BLOCKED", "2026-09-02T00:00:00Z")}))
        self.assertTrue(store.was_executed(store.history().get("QA-A")))

    def test_no_history_is_not_executed(self):
        self.assertFalse(store.was_executed(store.history().get("QA-A")))


if __name__ == "__main__":
    unittest.main()
