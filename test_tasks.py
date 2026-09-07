from __future__ import annotations

import json
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import tasks


def _create_from_process(number: int) -> None:
    tasks.create(f"concurrent {number}")


class TasksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        # BOARD_DIR is the one path the store derives every file from; the
        # temporary board has to be complete, or a test writes into the real one.
        self.originals = tasks.BOARD_DIR, tasks.STORE, tasks.SHOTS, tasks.LOCK
        tasks.BOARD_DIR = root
        tasks.STORE = root / "tasks.json"
        tasks.SHOTS = root / "shots"
        tasks.LOCK = root / "tasks.lock"

    def tearDown(self) -> None:
        tasks.BOARD_DIR, tasks.STORE, tasks.SHOTS, tasks.LOCK = self.originals
        self.temp.cleanup()

    def test_archive_is_recoverable_and_requires_done(self) -> None:
        task = tasks.create("finish me")
        with self.assertRaisesRegex(ValueError, "only a done task"):
            tasks.update(task["id"], archived=True)

        tasks.update(task["id"], status="done")
        archived = tasks.update(task["id"], "test", archived=True)
        self.assertTrue(archived["archived"])
        self.assertEqual("test", archived["archived_by"])

        restored = tasks.update(task["id"], archived=False)
        self.assertFalse(restored["archived"])
        self.assertEqual("", restored["archived_at"])

    def test_a_new_sprint_carries_the_unfinished_work_and_leaves_the_backlog(self) -> None:
        doing = tasks.create("in flight", "doing")
        parked = tasks.create("someday", "backlog")
        shipped = tasks.create("shipped", "done")

        first = tasks.create_sprint("Sprint 1")
        self.assertEqual([doing["id"]], first["moved"])
        self.assertEqual("", tasks.read()["tasks"][1]["sprint"])   # the backlog card

        # A card raised now joins the round; one raised into the backlog does not.
        fresh = tasks.create("raised mid-sprint")
        self.assertEqual(first["id"], fresh["sprint"])
        self.assertEqual("", tasks.create("parked mid-sprint", "backlog")["sprint"])

        second = tasks.create_sprint("Sprint 2")
        self.assertEqual({doing["id"], fresh["id"]}, set(second["moved"]))
        by_id = {t["id"]: t for t in tasks.read()["tasks"]}
        self.assertEqual("", by_id[parked["id"]]["sprint"])
        self.assertEqual("", by_id[shipped["id"]].get("sprint", ""))
        self.assertEqual(second["id"], tasks.sprints()["current"])

    def test_adopting_claims_the_work_finished_before_sprints_existed(self) -> None:
        old_done = tasks.create("shipped long ago", "done")
        parked = tasks.create("someday", "backlog")
        current = tasks.create_sprint("Sprint 1")
        in_flight = tasks.create("in flight", "doing")

        history = tasks.create_sprint("Before sprints", adopt=True)
        self.assertEqual([old_done["id"]], history["moved"])
        by_id = {t["id"]: t for t in tasks.read()["tasks"]}
        self.assertEqual(history["id"], by_id[old_done["id"]]["sprint"])
        self.assertEqual("", by_id[parked["id"]]["sprint"])
        # It claims history without becoming the round you are in.
        self.assertEqual(current["id"], tasks.sprints()["current"])
        self.assertEqual(current["id"], by_id[in_flight["id"]]["sprint"])

    def test_the_backlog_is_the_one_column_that_changes_a_cards_sprint(self) -> None:
        tasks.create_sprint("Sprint 1")
        task = tasks.create("promote me")
        parked = tasks.update(task["id"], status="backlog")
        self.assertEqual("", parked["sprint"])
        promoted = tasks.update(task["id"], status="todo")
        self.assertEqual("S-01", promoted["sprint"])
        # Every other move leaves the round alone.
        self.assertEqual("S-01", tasks.update(task["id"], status="done")["sprint"])

    def test_concurrent_creates_do_not_lose_cards_or_reuse_ids(self) -> None:
        process_count = 12
        context = multiprocessing.get_context("fork")
        processes = [context.Process(target=_create_from_process, args=(n,))
                     for n in range(process_count)]
        for process in processes:
            process.start()
        for process in processes:
            process.join(10)

        self.assertTrue(all(process.exitcode == 0 for process in processes))
        saved = tasks.read()["tasks"]
        self.assertEqual(process_count, len(saved))
        self.assertEqual(process_count, len({task["id"] for task in saved}))

    def test_review_is_open_and_can_return_to_work(self) -> None:
        task = tasks.create("Decision needed", status="review")
        self.assertEqual(1, tasks.state()["columns"]["review"])
        self.assertEqual(1, tasks.state()["open"])
        with self.assertRaisesRegex(ValueError, "only a done task"):
            tasks.update(task["id"], archived=True)
        tasks.update(task["id"], "mostafa", status="todo")
        saved = tasks.read()["tasks"][0]
        self.assertEqual("todo", saved["status"])
        self.assertEqual("mostafa", saved["moves"][-1]["by"])
        self.assertEqual(0, tasks.state()["columns"]["review"])

    def test_backlog_is_a_valid_open_state_and_can_be_promoted(self) -> None:
        task = tasks.create("Parked idea", status="backlog")
        self.assertEqual(1, tasks.state()["columns"]["backlog"])
        self.assertEqual(1, tasks.state()["open"])
        tasks.update(task["id"], "mostafa", status="todo")
        saved = tasks.read()["tasks"][0]
        self.assertEqual("todo", saved["status"])
        self.assertEqual("mostafa", saved["moves"][-1]["by"])



    def test_the_board_is_split_by_sprint_and_a_closed_round_stops_changing(self) -> None:
        # One round with work in it, then a second opened on top: the first
        # round's file is now history and must never be rewritten again.
        old = tasks.create("shipped last round")
        tasks.update(old["id"], status="done")
        tasks.create_sprint("Sprint 1")
        tasks.create_sprint("Sprint 2")

        board = Path(self.temp.name)
        first = next(p for p in (board / "sprints").iterdir() if p.name.startswith("S-01"))
        self.assertTrue((board / "meta.json").exists())
        self.assertTrue((board / "backlog.json").exists())

        before = first.read_bytes(), first.stat().st_mtime_ns

        # Work that has nothing to do with the closed round.
        fresh = tasks.create("this round's work")
        tasks.update(fresh["id"], status="doing")
        tasks.create("parked", status="backlog")

        self.assertEqual(before, (first.read_bytes(), first.stat().st_mtime_ns),
                         "a closed sprint's file was rewritten by unrelated work")

        # And the whole board still reads back as one list.
        ids = {t["id"] for t in tasks.read()["tasks"]}
        self.assertIn(old["id"], ids)
        self.assertIn(fresh["id"], ids)

    def test_a_split_board_is_read_from_the_single_file_until_it_is_written(self) -> None:
        # The migration path: a project whose board is still one file reads it,
        # and the first write spreads it out without losing anything.
        legacy = Path(self.temp.name) / "tasks.json"
        legacy.write_text(json.dumps({"tasks": [
            {"id": "T-0001", "title": "old", "status": "todo", "kind": "task"},
            {"id": "T-0002", "title": "parked", "status": "backlog", "kind": "task"},
        ]}), encoding="utf-8")
        self.assertEqual(2, len(tasks.read()["tasks"]))

        tasks.create("new one")
        self.assertEqual(3, len(tasks.read()["tasks"]))
        self.assertTrue((Path(self.temp.name) / "meta.json").exists())
        backlog = json.loads((Path(self.temp.name) / "backlog.json").read_text())
        self.assertEqual(["T-0002"], [t["id"] for t in backlog["tasks"]])

if __name__ == "__main__":
    unittest.main()
