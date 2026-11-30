from __future__ import annotations

import io
import json
import multiprocessing
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from caddie.work import board_store
from caddie.work import task as task_cli
from caddie.work import tasks
from caddie import PACKAGE_DIR


class BoardPageFilterTest(unittest.TestCase):
    def test_task_column_filter_does_not_receive_array_index_as_ignore_flag(self):
        source=(PACKAGE_DIR / 'work' / 'board.py').read_text()
        self.assertIn('all.filter(task => taskVisible(task, false))',source)
        self.assertIn('linkedTaskColumn ? {...tstate, col:savedTaskColumn} : tstate',source)
        self.assertIn('tstate.col === "all" ? shownCols() : COLS.filter',source)

    def test_task_titles_wrap_unbreakable_identifiers(self):
        source=(PACKAGE_DIR / 'work' / 'board.py').read_text()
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


class McpCardLineTest(unittest.TestCase):
    def test_board_lines_show_the_whole_kind_and_the_story_link(self) -> None:
        from caddie.clients import mcp_server
        story = mcp_server._card_line({"id": "T-0001", "status": "todo", "kind": "story",
                                       "title": "Sign-in"}, {"T-0001": (1, 2)})
        self.assertIn(" story ", story)
        self.assertNotIn(" stor ", story)
        self.assertIn("1 of 2 done", story)
        bug = mcp_server._card_line({"id": "T-0002", "status": "todo", "kind": "bug",
                                     "title": "Login fails", "story": "T-0001"})
        self.assertIn(" bug ", bug)
        self.assertIn("story T-0001", bug)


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

    # -- stories ---------------------------------------------------------------

    def test_a_story_is_a_kind_with_acceptance_criteria(self) -> None:
        story = tasks.create("Checkout works offline", kind="story",
                             notes="As a shopper I want ... so that ...",
                             acceptance=["  Cart survives a reload ", "", "Pay later is offered"])
        self.assertEqual("story", story["kind"])
        self.assertEqual(["Cart survives a reload", "Pay later is offered"], story["acceptance"])
        self.assertNotIn("story", story)
        task = tasks.create("Cache the cart")
        self.assertEqual("", task["story"])
        self.assertNotIn("acceptance", task)

        summary = tasks.payload()["summary"]
        self.assertEqual({"bug": 0, "task": 1, "story": 1}, summary["kinds"])
        self.assertEqual({"bug": 0, "task": 1, "story": 1},
                         tasks.overview()["summary"]["kinds"])

        edited = tasks.update(story["id"], acceptance=["Only this one"])
        self.assertEqual(["Only this one"], edited["acceptance"])
        with self.assertRaisesRegex(ValueError, "only a story has acceptance"):
            tasks.update(task["id"], acceptance=["nope"])
        with self.assertRaisesRegex(ValueError, "at most %d" % tasks.MAX_ACCEPTANCE):
            tasks.update(story["id"], acceptance=["x"] * (tasks.MAX_ACCEPTANCE + 1))
        with self.assertRaisesRegex(ValueError, "%d characters" % tasks.MAX_ACCEPTANCE_CHARS):
            tasks.update(story["id"], acceptance=["y" * (tasks.MAX_ACCEPTANCE_CHARS + 1)])
        with self.assertRaisesRegex(ValueError, "list"):
            tasks.update(story["id"], acceptance="one line")
        # Criteria are text: a null or a number is refused, not stored as "None" or "1".
        with self.assertRaisesRegex(ValueError, "must be text"):
            tasks.update(story["id"], acceptance=[1, None, "ok"])
        with self.assertRaisesRegex(ValueError, "must be text"):
            tasks.create("Numbers", kind="story", acceptance=["ok", None])
        self.assertNotIn("Numbers", [t["title"] for t in tasks.read()["tasks"]])
        # A refused edit changes nothing.
        self.assertEqual(["Only this one"],
                         {t["id"]: t for t in tasks.read()["tasks"]}[story["id"]]["acceptance"])

    def test_tasks_and_bugs_link_to_an_existing_story_and_unlink_with_empty(self) -> None:
        story = tasks.create("Sign-in", kind="story")
        task = tasks.create("Login form", story=story["id"].lower())
        self.assertEqual(story["id"], task["story"])
        bug = tasks.create("Crash on submit", kind="bug")
        self.assertEqual(story["id"], tasks.update(bug["id"], story=story["id"])["story"])
        self.assertEqual("", tasks.update(bug["id"], story="")["story"])
        # Leaving the field out leaves the link alone.
        self.assertEqual(story["id"], tasks.update(task["id"], title="Login form v2")["story"])

    def test_a_link_must_name_an_existing_story(self) -> None:
        story = tasks.create("Sign-in", kind="story")
        task = tasks.create("Plain task")
        with self.assertRaisesRegex(ValueError, "no story named T-0099"):
            tasks.create("orphan", story="T-0099")
        with self.assertRaisesRegex(ValueError, "is not a story"):
            tasks.create("linked to a task", story=task["id"])
        with self.assertRaisesRegex(ValueError, "no story named T-0099"):
            tasks.update(task["id"], story="T-0099")
        with self.assertRaisesRegex(ValueError, "is not a story"):
            tasks.update(story["id"], kind="task", story=task["id"])
        self.assertEqual(2, len(tasks.read()["tasks"]), "a refused create still wrote a card")

    def test_a_story_cannot_belong_to_a_story(self) -> None:
        epic = tasks.create("Sign-in", kind="story")
        with self.assertRaisesRegex(ValueError, "cannot belong to another story"):
            tasks.create("Sub-story", kind="story", story=epic["id"])
        other = tasks.create("Profile", kind="story")
        with self.assertRaisesRegex(ValueError, "cannot belong to another story"):
            tasks.update(other["id"], story=epic["id"])
        # A linked task cannot become a story while it still names one.
        task = tasks.create("Login form", story=epic["id"])
        with self.assertRaisesRegex(ValueError, "cannot belong to another story"):
            tasks.update(task["id"], kind="story")
        promoted = tasks.update(task["id"], kind="story", story="")
        self.assertEqual("story", promoted["kind"])
        self.assertNotIn("story", promoted)

    def test_a_story_with_cards_keeps_its_kind_until_they_are_unlinked(self) -> None:
        story = tasks.create("Sign-in", kind="story")
        child = tasks.create("Login form", story=story["id"])
        with self.assertRaisesRegex(ValueError, "1 linked card"):
            tasks.update(story["id"], kind="task")
        tasks.update(child["id"], story="")
        self.assertEqual("task", tasks.update(story["id"], kind="task")["kind"])

    def test_a_story_made_a_task_or_bug_drops_its_acceptance(self) -> None:
        story = tasks.create("Sign-in", kind="story", acceptance=["A person signs in"])
        made = tasks.update(story["id"], kind="bug")
        self.assertNotIn("acceptance", made)
        stored = {t["id"]: t for t in tasks.read()["tasks"]}[story["id"]]
        self.assertNotIn("acceptance", stored)
        # Made a story again, it starts with no criteria rather than the old ones.
        self.assertEqual([], tasks.update(story["id"], kind="story")["acceptance"])

    def _forget_the_mark(self) -> None:
        """Make the board look like one written before ids had a high-water mark."""
        if isinstance(tasks.STORAGE, board_store.FileStore):
            path = Path(self.temp.name) / "meta.json"
            meta = json.loads(path.read_text())
            meta.pop("last_id", None)
            path.write_text(json.dumps(meta))
        else:
            conn = sqlite3.connect(str(tasks.STORAGE.path))
            with conn:
                conn.execute("DELETE FROM meta WHERE key='last_id'")
            conn.close()
        self.assertEqual(0, tasks.STORAGE.last_id())

    def test_a_deleted_cards_id_is_never_handed_out_again(self) -> None:
        first = tasks.create("one")
        second = tasks.create("two")
        self.assertEqual(2, tasks.STORAGE.last_id())
        self.assertTrue(tasks.delete(second["id"]))
        third = tasks.create("three")
        self.assertEqual("T-0003", third["id"])
        tasks.delete(third["id"])
        tasks.delete(first["id"])
        self.assertEqual([], tasks.read()["tasks"])
        self.assertEqual("T-0004", tasks.create("four")["id"])
        self.assertEqual(4, tasks.STORAGE.last_id())
        # The mark is board data, not a field of the board's public shape.
        self.assertNotIn("last_id", tasks.read())
        if isinstance(tasks.STORAGE, board_store.FileStore):
            meta = Path(self.temp.name) / "meta.json"
            self.assertEqual(4, json.loads(meta.read_text())["last_id"])
            # Only a new card moves it, so editing work does not touch meta.json.
            before = meta.read_bytes(), meta.stat().st_mtime_ns
            tasks.update("T-0004", status="doing")
            self.assertEqual(before, (meta.read_bytes(), meta.stat().st_mtime_ns))

    def test_a_board_without_the_mark_keeps_working_and_gains_it(self) -> None:
        tasks.create("one")
        tasks.create("two")
        self._forget_the_mark()
        # Falls back to the highest live id, as boards always did.
        self.assertEqual("T-0003", tasks.create("three")["id"])
        self.assertEqual(3, tasks.STORAGE.last_id())
        # Deleting the highest card of a board with no mark still records it.
        self._forget_the_mark()
        tasks.delete("T-0003")
        self.assertEqual(3, tasks.STORAGE.last_id())
        self.assertEqual("T-0004", tasks.create("four")["id"])

    def test_a_damaged_mark_is_ignored_rather_than_trusted(self) -> None:
        tasks.create("one")
        if isinstance(tasks.STORAGE, board_store.FileStore):
            path = Path(self.temp.name) / "meta.json"
            meta = json.loads(path.read_text())
            meta["last_id"] = "not a number"
            path.write_text(json.dumps(meta))
        else:
            conn = sqlite3.connect(str(tasks.STORAGE.path))
            with conn:
                conn.execute("UPDATE meta SET value='-7' WHERE key='last_id'")
            conn.close()
        self.assertEqual(0, tasks.STORAGE.last_id())
        self.assertEqual("T-0002", tasks.create("two")["id"])

    def test_deleting_a_story_unlinks_its_cards_and_keeps_them(self) -> None:
        story = tasks.create("Sign-in", kind="story")
        task = tasks.create("Login form", story=story["id"])
        bug = tasks.create("Crash on submit", kind="bug", story=story["id"])
        loose = tasks.create("Unrelated")
        self.assertTrue(tasks.delete(story["id"]))
        by_id = {t["id"]: t for t in tasks.read()["tasks"]}
        self.assertEqual({task["id"], bug["id"], loose["id"]}, set(by_id))
        self.assertEqual("", by_id[task["id"]]["story"])
        self.assertEqual("", by_id[bug["id"]]["story"])
        self.assertEqual("", by_id[loose["id"]]["story"])

    def test_the_cli_adds_a_story_and_links_a_task_to_it(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(0, task_cli.main(["add", "Sign-in", "--kind", "story",
                                               "--accept", "A person signs in", "--by", "test"]))
            story = tasks.read()["tasks"][0]
            self.assertEqual(0, task_cli.main(["add", "Login form", "--story", story["id"]]))
            child = tasks.read()["tasks"][1]
            self.assertIn("(story %s)" % story["id"], out.getvalue())
            self.assertEqual(0, task_cli.main(["edit", child["id"], "--story", ""]))
        self.assertEqual(["A person signs in"], story["acceptance"])
        self.assertEqual("", {t["id"]: t for t in tasks.read()["tasks"]}[child["id"]]["story"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(1, task_cli.main(["add", "Orphan", "--story", "T-0099"]))
        self.assertIn("no story named T-0099", err.getvalue())

    def test_story_fields_survive_the_storage_round_trip(self) -> None:
        story = tasks.create("Sign-in", kind="story", acceptance=["One", "Two"])
        task = tasks.create("Login form", kind="bug", story=story["id"])
        # A fresh store over the same place, so nothing is answered from memory.
        tasks.STORAGE = self.storage(Path(self.temp.name))
        by_id = {t["id"]: t for t in tasks.read()["tasks"]}
        self.assertEqual(["One", "Two"], by_id[story["id"]]["acceptance"])
        self.assertEqual("story", by_id[story["id"]]["kind"])
        self.assertEqual(story["id"], by_id[task["id"]]["story"])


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
