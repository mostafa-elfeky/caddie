from __future__ import annotations

import json
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import board_store
import tasks


class BoardPageFilterTest(unittest.TestCase):
    def test_task_column_filter_does_not_receive_array_index_as_ignore_flag(self):
        source=Path(__file__).with_name('board.py').read_text()
        self.assertIn('all.filter(task => taskVisible(task, false))',source)
        self.assertIn('linkedTaskColumn ? {...tstate, col:savedTaskColumn} : tstate',source)
        self.assertIn('tstate.col === "all" ? shownCols() : COLS.filter',source)

    def test_task_titles_wrap_unbreakable_identifiers(self):
        source=Path(__file__).with_name('board.py').read_text()
        title_rule=source[source.index('.task h3{'):source.index('.task .tnotes{')]
        self.assertIn('overflow-wrap:anywhere',title_rule)


def _create_from_process(backend: str, root: str, number: int) -> None:
    """One card, from a genuinely separate interpreter.

    Spawned rather than forked, and not only for tidiness: SQLite cannot be
    used in a child that was forked from a parent which had already used it —
    every such child segfaults, on macOS at least. A second console is a second
    process, never a fork of this one, so spawn is also what the test is
    supposed to be simulating.
    """
    board = Path(root)
    tasks.STORAGE = (board_store.SqliteStore(board / "board.db")
                     if backend == "sqlite" else board_store.FileStore(board))
    tasks.BOARD_DIR = board
    tasks.SHOTS = board / "shots"
    tasks.create(f"concurrent {number}")


class BoardCase(unittest.TestCase):
    """The board's rules, against whichever backend `storage()` returns.

    Subclassed once per backend at the bottom of this file. The rules about
    ids, sprints and moves belong to the board and not to the way it is
    stored, so the same assertions have to hold for every store — a suite that
    only ever ran against files would let a second backend drift the first
    time somebody added a field.
    """

    backend = ""

    def storage(self, root: Path):
        raise NotImplementedError

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        # STORAGE is what every read and write goes through; redirecting the
        # paths alone would leave the store pointed at the real board, which is
        # exactly the bug this replaced.
        self.originals = tasks.STORAGE, tasks.BOARD_DIR, tasks.SHOTS
        tasks.STORAGE = self.storage(root)
        tasks.BOARD_DIR = root
        tasks.SHOTS = root / "shots"

    def tearDown(self) -> None:
        tasks.STORAGE, tasks.BOARD_DIR, tasks.SHOTS = self.originals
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
        context = multiprocessing.get_context("spawn")
        processes = [context.Process(target=_create_from_process,
                                     args=(self.backend, self.temp.name, n))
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

    def test_payload_carries_the_board_owned_open_summary_and_vocabulary(self) -> None:
        tasks.create("Queued", status="todo")
        tasks.create("Building", status="doing")
        tasks.create("Decision", status="review")
        tasks.create("Parked", status="backlog")
        tasks.create("Shipped", status="done")

        payload = tasks.payload()
        summary = payload["summary"]
        # Parked work is not work in flight: the Backlog card is counted as
        # parked, and it is neither "open" nor a segment of the open bar.
        self.assertEqual(3, summary["open"])
        self.assertEqual(1, summary["parked"])
        self.assertEqual(1, summary["columns"]["review"])
        by_id = {column["id"]: column for column in summary["open_columns"]}
        self.assertNotIn("backlog", by_id)
        self.assertEqual("needs your review", by_id["review"]["one"])
        self.assertEqual("need your review", by_id["review"]["many"])

    def test_backlog_is_parked_not_open_and_can_be_promoted(self) -> None:
        task = tasks.create("Parked idea", status="backlog")
        self.assertEqual(1, tasks.state()["columns"]["backlog"])
        self.assertEqual(0, tasks.state()["open"])
        self.assertEqual(1, tasks.state()["parked"])
        tasks.update(task["id"], "mostafa", status="todo")
        saved = tasks.read()["tasks"][0]
        self.assertEqual("todo", saved["status"])
        self.assertEqual("mostafa", saved["moves"][-1]["by"])
        self.assertEqual(1, tasks.state()["open"])



    def test_one_file_per_card_so_two_people_adding_work_do_not_collide(self) -> None:
        # The layout is the whole reason a second developer is possible: a card
        # is its own file, so two branches adding cards write two different new
        # files instead of both appending to the end of one array.
        if not isinstance(tasks.STORAGE, board_store.FileStore):
            self.skipTest("layout is a file-store concern")
        first = tasks.create("mine")
        second = tasks.create("theirs")
        cards = Path(self.temp.name) / "cards"
        self.assertEqual({first["id"] + ".json", second["id"] + ".json"},
                         {p.name for p in cards.glob("*.json")})

        # And a card nobody touched is not rewritten by unrelated work, so it
        # does not turn up in a diff it has nothing to do with.
        untouched = cards / (first["id"] + ".json")
        before = untouched.read_bytes(), untouched.stat().st_mtime_ns
        tasks.update(second["id"], status="doing")
        tasks.create("a third")
        self.assertEqual(before, (untouched.read_bytes(), untouched.stat().st_mtime_ns),
                         "an untouched card was rewritten by unrelated work")

    def test_the_board_has_no_timestamp_of_its_own_to_collide_on(self) -> None:
        # `updated` used to be stored at board level and rewritten on every
        # write, which made any two concurrent branches conflict on one line
        # without disagreeing about anything. It is derived now.
        task = tasks.create("something")
        self.assertEqual(task["updated"], tasks.read()["updated"])
        if isinstance(tasks.STORAGE, board_store.FileStore):
            meta = json.loads((Path(self.temp.name) / "meta.json").read_text())
            self.assertNotIn("updated", meta)

    def test_an_older_board_is_read_where_it_was_until_it_is_written(self) -> None:
        # A project whose board is still one tasks.json reads it, and the first
        # write converts it without losing anything. That is what makes the
        # layout change a migration rather than a flag day.
        if not isinstance(tasks.STORAGE, board_store.FileStore):
            self.skipTest("legacy layouts are a file-store concern")
        legacy = Path(self.temp.name) / "tasks.json"
        legacy.write_text(json.dumps({"tasks": [
            {"id": "T-0001", "title": "old", "status": "todo", "kind": "task"},
            {"id": "T-0002", "title": "parked", "status": "backlog", "kind": "task"},
        ]}), encoding="utf-8")
        self.assertEqual(2, len(tasks.read()["tasks"]))

        fresh = tasks.create("new one")
        self.assertEqual("T-0003", fresh["id"], "the id counter ignored the old board")
        self.assertEqual(3, len(tasks.read()["tasks"]))
        cards = Path(self.temp.name) / "cards"
        self.assertEqual({"T-0001.json", "T-0002.json", "T-0003.json"},
                         {p.name for p in cards.glob("*.json")})


class FilesTest(BoardCase):
    backend = "files"

    def storage(self, root: Path):
        return board_store.FileStore(root)


class SqliteTest(BoardCase):
    backend = "sqlite"

    def storage(self, root: Path):
        return board_store.SqliteStore(root / "board.db")


# The base class is the shared suite, not a test in its own right.
del BoardCase


if __name__ == "__main__":
    unittest.main()
