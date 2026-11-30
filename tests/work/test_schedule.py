"""Automatic scripts: schedule parsing, the clock, the scheduler's decisions, the API and the page."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import caddie
from caddie.clients import mcp_server
from caddie.serving import nav, serve
from caddie.run import runner
from caddie.work import schedule
from caddie import PACKAGE_DIR, WEB_DIR
from caddie.serving import web_assets

CAIRO = ZoneInfo("Africa/Cairo")


def cairo(*parts):
    return dt.datetime(*parts, tzinfo=CAIRO).timestamp()


class ParseTest(unittest.TestCase):
    def test_manual_is_the_default_and_needs_nothing_else(self):
        info = schedule.parse({"id": "x", "cmd": "true"})
        self.assertEqual(("manual", None, ""), (info["mode"], info["schedule"], info["error"]))

    def test_times_of_day_are_sorted_padded_and_deduplicated(self):
        info = schedule.parse({"id": "x", "cmd": "true", "mode": "automatic",
                               "schedule": {"at": ["21:00", "9:30", "21:00"], "tz": "Africa/Cairo"}})
        self.assertEqual("", info["error"])
        self.assertEqual(["09:30", "21:00"], info["schedule"]["at"])
        self.assertEqual(list(schedule.DAYS), info["schedule"]["days"])
        self.assertTrue(info["enabled"])

    def test_interval_bounds(self):
        self.assertEqual(1800, schedule.normalise({"every": "30m"})["seconds"])
        self.assertEqual(7200, schedule.normalise({"every": "2h"})["seconds"])
        for bad in ("1m", "25h", "soon", "", 30):
            with self.subTest(bad=bad), self.assertRaises(schedule.ScheduleError):
                schedule.normalise({"every": bad})

    def test_bad_schedules_are_reported_on_the_script_not_raised(self):
        cases = {
            "no schedule": {},
            "both": {"schedule": {"at": ["13:00"], "every": "1h"}},
            "bad time": {"schedule": {"at": ["25:00"]}},
            "bad day": {"schedule": {"at": ["13:00"], "days": ["funday"]}},
            "bad zone": {"schedule": {"at": ["13:00"], "tz": "Mars/Olympus"}},
            "typo field": {"schedule": {"time": "13:00"}},
            "enabled not bool": {"schedule": {"at": ["13:00"]}, "enabled": "yes"},
        }
        for name, extra in cases.items():
            with self.subTest(name):
                info = schedule.parse({"id": "x", "cmd": "true", "mode": "automatic", **extra})
                self.assertTrue(info["error"], name)
        self.assertIn("manual", schedule.parse({"id": "x", "cmd": "t", "mode": "sometimes"})["error"])

    def test_a_service_cannot_be_automatic(self):
        info = schedule.parse({"id": "x", "cmd": "serve", "service": True, "mode": "automatic",
                               "schedule": {"every": "1h"}})
        self.assertIn("service", info["error"])

    def test_words(self):
        self.assertEqual("13:00 and 21:00 Cairo, every day",
                         schedule.describe(schedule.normalise({"at": ["13:00", "21:00"], "tz": "Africa/Cairo"})))
        self.assertEqual("every 30 minutes", schedule.describe(schedule.normalise({"every": "30m"})))
        self.assertEqual("every hour, weekdays",
                         schedule.describe(schedule.normalise({"every": "1h", "days": ["mon", "tue", "wed", "thu", "fri"]})))
        self.assertEqual("08:00, Mon and Fri", schedule.describe(schedule.normalise({"at": "08:00", "days": ["fri", "mon"]})))

    def test_the_edit_line_round_trips(self):
        for line, expected in {
            "13:00, 21:00 Africa/Cairo": {"at": ["13:00", "21:00"], "tz": "Africa/Cairo"},
            "13:00 and 21:00 mon-fri": {"at": ["13:00", "21:00"], "days": ["mon", "tue", "wed", "thu", "fri"]},
            "every 30m": {"every": "30m"},
            "every 2 h weekends UTC": {"every": "2h", "days": ["sat", "sun"], "tz": "UTC"},
            "monday 7:30 wednesday": {"at": ["07:30"], "days": ["mon", "wed"]},
        }.items():
            with self.subTest(line):
                parsed = schedule.parse_text(line)
                self.assertEqual({"mode": "automatic", "schedule": expected}, parsed)
                script = {"id": "x", "cmd": "t", "mode": "automatic", "schedule": expected}
                self.assertEqual(parsed, schedule.parse_text(schedule.to_text(script)))
        self.assertEqual({"mode": "manual"}, schedule.parse_text("manual"))
        for bad in ("", "soon", "13:00 every 30m", "9:5", "every"):
            with self.subTest(bad=bad), self.assertRaises(schedule.ScheduleError):
                schedule.parse_text(bad)


class ClockTest(unittest.TestCase):
    def test_slots_in_a_zone_respect_days(self):
        sched = schedule.normalise({"at": ["13:00", "21:00"], "days": ["fri"], "tz": "Africa/Cairo"})
        # Thursday 2026-11-19 00:00 to Saturday 2026-11-21 23:59 Cairo.
        found = schedule.slots(sched, cairo(2026, 11, 19), cairo(2026, 11, 21, 23, 59))
        self.assertEqual([cairo(2026, 11, 20, 13), cairo(2026, 11, 20, 21)], found)

    def test_slot_window_is_open_at_the_start_and_closed_at_the_end(self):
        sched = schedule.normalise({"at": ["13:00"], "tz": "Africa/Cairo"})
        slot = cairo(2026, 11, 20, 13)
        self.assertEqual([slot], schedule.slots(sched, slot - 1, slot))
        self.assertEqual([], schedule.slots(sched, slot, slot + 60))

    def test_zone_changes_the_instant(self):
        utc = schedule.normalise({"at": ["13:00"], "tz": "UTC"})
        egypt = schedule.normalise({"at": ["13:00"], "tz": "Africa/Cairo"})
        start = cairo(2026, 11, 20)
        self.assertEqual(2 * 3600, schedule.next_slot(utc, start) - schedule.next_slot(egypt, start))

    def test_intervals_start_at_midnight_in_the_zone(self):
        sched = schedule.normalise({"every": "2h", "tz": "Africa/Cairo"})
        found = schedule.slots(sched, cairo(2026, 11, 20), cairo(2026, 11, 21))
        self.assertEqual(12, len(found))
        self.assertEqual(cairo(2026, 11, 20, 2), found[0])
        self.assertEqual(cairo(2026, 11, 21), found[-1])

    def test_next_slot_skips_days_off(self):
        sched = schedule.normalise({"at": ["09:00"], "days": ["mon"], "tz": "Africa/Cairo"})
        # Friday 2026-11-20 -> Monday 2026-11-23.
        self.assertEqual(cairo(2026, 11, 23, 9), schedule.next_slot(sched, cairo(2026, 11, 20, 10)))


class FakeRun:
    def __init__(self, script_id, run_id):
        self.script_id, self.id, self.done = script_id, run_id, False

    def meta(self):
        return {"id": self.id, "status": "running", "exit_code": None, "log": "runs/x/output.log"}


class SchedulerTest(unittest.TestCase):
    """tick() against a fake registry and a fake runner: what it decides, and what it records."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.scripts = [{"id": "post", "cmd": "true", "mode": "automatic", "confirm": True,
                         "schedule": {"at": ["13:00", "21:00"], "tz": "Africa/Cairo"}}]
        self.started = []
        self.live = {}
        patches = [
            patch.object(schedule, "_state_path", return_value=self.root / "var" / "schedule.json"),
            patch.object(runner, "load_scripts", side_effect=lambda: [dict(s) for s in self.scripts]),
            patch.object(runner, "live_run_for", side_effect=lambda sid: self.live.get(sid)),
            patch.object(runner, "start_script", side_effect=self._start),
            patch.object(schedule, "_run_meta", return_value=None),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def _start(self, sid, *args, **kwargs):
        self.started.append((sid, kwargs))
        return FakeRun(sid, "run-%d" % len(self.started)), None

    def history(self, sid="post"):
        return json.loads((self.root / "var" / "schedule.json").read_text())["scripts"][sid].get("history", [])

    def test_first_sight_owes_nothing_then_a_due_slot_runs_once(self):
        boot = cairo(2026, 11, 20, 12, 59, 30)
        self.assertEqual([], schedule.tick(boot, started_at=boot))
        decisions = schedule.tick(cairo(2026, 11, 20, 13, 0, 5), started_at=boot)
        self.assertEqual(["ran"], [d["outcome"] for d in decisions])
        self.assertEqual("schedule", self.started[0][1]["trigger"])
        self.assertIn("13:00", self.started[0][1]["schedule_slot"])
        # The next tick has nothing new to do.
        self.assertEqual([], schedule.tick(cairo(2026, 11, 20, 13, 0, 25), started_at=boot))
        self.assertEqual(1, len(self.started))

    def test_skips_a_slot_while_the_last_run_is_still_going(self):
        boot = cairo(2026, 11, 20, 12, 59)
        schedule.tick(boot, started_at=boot)
        self.live["post"] = FakeRun("post", "run-old")
        decisions = schedule.tick(cairo(2026, 11, 20, 13, 0, 10), started_at=boot)
        self.assertEqual([("skipped", "still running", "run-old")],
                         [(d["outcome"], d["note"], d["run_id"]) for d in decisions])
        self.assertEqual([], self.started)

    def test_slots_passed_while_the_console_was_down_are_missed_not_back_filled(self):
        last_seen = cairo(2026, 11, 19, 12)
        schedule.tick(last_seen, started_at=last_seen)
        boot = cairo(2026, 11, 20, 22)   # 19th 13:00, 19th 21:00, 20th 13:00, 20th 21:00 all passed
        decisions = schedule.tick(boot, started_at=boot)
        self.assertEqual(["missed"], [d["outcome"] for d in decisions])
        self.assertEqual(4, decisions[0]["count"])
        self.assertEqual("the console was not running", decisions[0]["note"])
        self.assertEqual(cairo(2026, 11, 20, 21), decisions[0]["slot"])
        self.assertEqual([], self.started)
        self.assertEqual("missed", self.history()[-1]["outcome"])

    def test_a_stale_slot_after_sleep_is_missed(self):
        boot = cairo(2026, 11, 20, 12)
        schedule.tick(boot, started_at=boot)
        # The process lived but did not tick from 12:00 until 13:20 (the Mac slept).
        decisions = schedule.tick(cairo(2026, 11, 20, 13, 20), started_at=boot)
        self.assertEqual([("missed", "the console was asleep or busy")],
                         [(d["outcome"], d["note"]) for d in decisions])
        self.assertEqual([], self.started)

    def test_only_the_newest_due_slot_runs(self):
        self.scripts[0]["schedule"] = {"every": "5m", "tz": "Africa/Cairo"}
        boot = cairo(2026, 11, 20, 12, 51)
        schedule.tick(boot, started_at=boot)
        decisions = schedule.tick(cairo(2026, 11, 20, 13, 0, 30), started_at=boot)
        self.assertEqual(["missed", "ran"], [d["outcome"] for d in decisions])
        self.assertEqual(1, len(self.started))

    def test_paused_records_nothing_and_resume_does_not_catch_up(self):
        self.scripts[0]["enabled"] = False
        boot = cairo(2026, 11, 20, 12)
        schedule.tick(boot, started_at=boot)
        self.assertEqual([], schedule.tick(cairo(2026, 11, 20, 13, 0, 10), started_at=boot))
        self.scripts[0]["enabled"] = True
        self.assertEqual([], schedule.tick(cairo(2026, 11, 20, 13, 0, 30), started_at=boot))
        self.assertEqual([], self.started)
        self.assertEqual([], self.history())

    def test_manual_and_broken_scripts_are_left_alone(self):
        self.scripts += [{"id": "by-hand", "cmd": "true"},
                         {"id": "broken", "cmd": "true", "mode": "automatic", "schedule": {"at": ["99:00"]}}]
        boot = cairo(2026, 11, 20, 12)
        schedule.tick(boot, started_at=boot)
        schedule.tick(cairo(2026, 11, 20, 13, 0, 5), started_at=boot)
        self.assertEqual(["post"], [sid for sid, _ in self.started])

    def test_a_refused_start_is_recorded_not_raised(self):
        boot = cairo(2026, 11, 20, 12, 59)
        schedule.tick(boot, started_at=boot)
        with patch.object(runner, "start_script", side_effect=ValueError("cwd leaves the checkout")):
            decisions = schedule.tick(cairo(2026, 11, 20, 13, 0, 5), started_at=boot)
        self.assertEqual([("error", "cwd leaves the checkout")], [(d["outcome"], d["note"]) for d in decisions])

    def test_a_broken_registry_does_not_raise(self):
        with patch.object(runner, "load_scripts", side_effect=ValueError("bad json")):
            self.assertEqual([], schedule.tick(time.time()))

    def test_concurrent_ticks_start_one_run(self):
        boot = cairo(2026, 11, 20, 12, 59)
        schedule.tick(boot, started_at=boot)
        moment = cairo(2026, 11, 20, 13, 0, 5)
        threads = [threading.Thread(target=schedule.tick, args=(moment, boot)) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(1, len(self.started))

    def test_annotate_reports_words_next_and_last(self):
        boot = cairo(2026, 11, 20, 12, 59)
        schedule.tick(boot, started_at=boot)
        schedule.tick(cairo(2026, 11, 20, 13, 0, 5), started_at=boot)
        entry = schedule.annotate({}, self.scripts[0], now=cairo(2026, 11, 20, 14))
        self.assertEqual(("automatic", True, "13:00 and 21:00 Cairo, every day"),
                         (entry["mode"], entry["enabled"], entry["schedule_words"]))
        self.assertEqual(cairo(2026, 11, 20, 21), entry["next_run"])
        self.assertEqual(("ran", "run-1"), (entry["last_scheduled"]["outcome"], entry["last_scheduled"]["run_id"]))
        self.scripts[0]["enabled"] = False
        self.assertIsNone(schedule.annotate({}, self.scripts[0])["next_run"])


class RunnerTriggerTest(unittest.TestCase):
    """A scheduled start skips the per-run approval and says so on the run."""

    def test_schedule_trigger_skips_approval_and_marks_the_run(self):
        script = {"id": "post", "cmd": "true", "confirm": True, "env": "Production"}
        with tempfile.TemporaryDirectory() as runs, \
                patch.object(runner, "RUNS", {}), patch.object(runner, "RUNS_DIR", runs), \
                patch.object(runner, "REPO_ROOT", runs), \
                patch.object(runner, "find_script", return_value=script), \
                patch.object(runner.Run, "start", lambda self: None):
            with self.assertRaises(ValueError):
                runner.start_script("post")   # by hand it still needs the person's approval
            run, note = runner.start_script("post", trigger="schedule", schedule_slot="2026-11-20 13:00")
            self.assertIsNone(note)
            meta = run.meta()
            self.assertEqual("schedule", meta["trigger"])
            self.assertIn("13:00 slot", meta["trigger_note"])
            self.assertIn("switching its schedule on is that consent", meta["trigger_note"])
            run._log_fh.close()

    def test_request_routes_cannot_pass_the_trigger(self):
        source = (PACKAGE_DIR / "serving" / "serve.py").read_text() + (PACKAGE_DIR / "clients" / "console_app.py").read_text()
        self.assertNotIn("trigger=", source.replace('trigger="schedule"', ""))


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ScheduleRoutesTest(unittest.TestCase):
    """A real worker on a temporary project: state, pause/resume/edit, who may do what, and no Approvals."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.project = self.root / "Proj"
        (self.project / ".console" / "scripts").mkdir(parents=True)
        self.registry = self.project / ".console" / "scripts" / "scripts.json"
        self.registry.write_text(json.dumps({"scripts": [
            {"id": "post", "name": "Post", "cmd": "echo post", "confirm": True, "group": "Social",
             "mode": "automatic", "enabled": False,
             "schedule": {"at": ["13:00", "21:00"], "tz": "Africa/Cairo"}},
            {"id": "tidy", "name": "Tidy", "cmd": "echo tidy", "mode": "automatic", "enabled": False,
             "schedule": {"every": "30m"}},
            {"id": "hand", "name": "Hand", "cmd": "echo hand"},
            {"id": "web", "name": "Web", "cmd": "sleep 1", "service": True},
            {"id": "bad", "name": "Bad", "cmd": "echo bad", "mode": "automatic", "schedule": {"at": ["31:00"]}},
        ]}, indent=2) + "\n")
        port = _free_port()
        self.log = (self.root / "server.log").open("ab")
        env = {**os.environ, "CADDIE_PROJECT": str(self.project), "CONSOLE_PORT": str(port),
               "CADDIE_PROJECTS_FILE": str(self.root / "projects.json"),
               "CADDIE_HUB_URL": f"http://localhost:{port}/", "PYTHONDONTWRITEBYTECODE": "1"}
        self.process = subprocess.Popen(caddie.command("serve", "--port", port, "--no-open"),
                                        cwd=caddie.HOME, env=env, stdout=self.log, stderr=self.log)
        self.addCleanup(self._stop)
        self.base = f"http://localhost:{port}"
        for _ in range(150):
            try:
                page = self.call("/scripts")
                break
            except OSError:
                time.sleep(.1)
        else:
            self.fail("worker did not start: " + (self.root / "server.log").read_text()[-2000:])
        self.token = re.search(r'window.CONSOLE_TOKEN="([^"]+)"', page).group(1)
        self.identity = json.loads(re.search(r"window.CONSOLE_IDENTITY=(\{[^;]+\});", page).group(1))

    def _stop(self):
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.log.close()
        self.temp.cleanup()

    def call(self, path, body=None, agent=False):
        headers = {"Content-Type": "application/json"}
        if body is not None:
            if agent:
                headers.update({"X-Console-Client": "mcp",
                                "X-Console-Token": (self.project / ".console/var/mcp-token").read_text().strip(),
                                "X-Console-Project": self.identity["project_id"],
                                "X-Console-Checkout": self.identity["checkout_id"]})
            else:
                headers["X-Console-Token"] = self.token
        data = json.dumps(body).encode() if body is not None else None
        with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=headers),
                                    timeout=15) as response:
            text = response.read().decode()
            return json.loads(text) if response.headers["Content-Type"].startswith("application/json") else text

    def refused(self, code, path, body=None, agent=False):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.call(path, body, agent)
        self.assertEqual(code, caught.exception.code)
        return caught.exception.read().decode()

    def scripts(self):
        return {s["id"]: s for s in self.call("/api/scripts/state?runs=0")["scripts"]}

    def test_state_pause_resume_edit_and_who_may(self):
        state = self.scripts()
        self.assertEqual(("automatic", False, "13:00 and 21:00 Cairo, every day", None),
                         (state["post"]["mode"], state["post"]["enabled"], state["post"]["schedule_words"],
                          state["post"]["next_run"]))
        self.assertEqual(("manual", ""), (state["hand"]["mode"], state["hand"]["schedule_error"]))
        self.assertIn("not a time of day", state["bad"]["schedule_error"])

        # The person resumes; next_run appears; the file says enabled.
        resumed = self.call("/api/scripts/schedule", {"script": "post", "action": "resume"})["script"]
        self.assertTrue(resumed["enabled"])
        self.assertIsNotNone(resumed["next_run"])
        on_disk = {s["id"]: s for s in json.loads(self.registry.read_text())["scripts"]}
        self.assertIs(True, on_disk["post"]["enabled"])

        # An assistant may pause anything, but not resume a script that needs confirmation.
        self.assertFalse(self.call("/api/scripts/schedule", {"script": "post", "action": "pause"}, agent=True)["script"]["enabled"])
        self.assertIn("only the person can resume",
                      self.refused(400, "/api/scripts/schedule", {"script": "post", "action": "resume"}, agent=True))
        self.assertTrue(self.call("/api/scripts/schedule", {"script": "tidy", "action": "resume"}, agent=True)["script"]["enabled"])
        self.assertIn("Only the person",
                      self.refused(400, "/api/scripts/schedule", {"script": "tidy", "action": "edit", "text": "every 1h"}, agent=True))

        # Edits: a manual script becomes automatic paused; a bad line or a service is refused.
        made = self.call("/api/scripts/schedule", {"script": "hand", "action": "edit", "text": "08:30 weekdays UTC"})["script"]
        self.assertEqual(("automatic", False, "08:30 UTC, weekdays"), (made["mode"], made["enabled"], made["schedule_words"]))
        self.assertIn("not a time", self.refused(400, "/api/scripts/schedule", {"script": "hand", "action": "edit", "text": "whenever"}))
        self.assertIn("service", self.refused(400, "/api/scripts/schedule", {"script": "web", "action": "edit", "text": "every 1h"}))
        self.assertIn("manual script", self.refused(400, "/api/scripts/schedule", {"script": "web", "action": "pause"}))
        back = self.call("/api/scripts/schedule", {"script": "hand", "action": "edit", "text": "manual"})["script"]
        self.assertEqual("manual", back["mode"])
        on_disk = {s["id"]: s for s in json.loads(self.registry.read_text())["scripts"]}
        self.assertNotIn("mode", on_disk["hand"])
        self.assertEqual("echo hand", on_disk["hand"]["cmd"])

    def test_approvals_are_gone(self):
        self.refused(404, "/approvals")
        self.refused(404, "/api/approvals")
        self.refused(404, "/api/approvals", {"kind": "x"})
        self.assertNotIn("Approvals", self.call("/scripts"))

    def test_a_finished_run_log_is_readable_after_it_left_memory(self):
        runs = self.project / ".console" / "var" / "runs" / "2026-11-20T13-00-00_post-abc"
        runs.mkdir(parents=True)
        (runs / "output.log").write_text("# started by its schedule\n$ echo post\npost\n")
        self.assertIn("post", self.call("/api/scripts/log?run=2026-11-20T13-00-00_post-abc"))
        self.refused(404, "/api/scripts/log?run=../../config.json")
        self.refused(404, "/api/scripts/log?run=nope")


class RemovalTest(unittest.TestCase):
    def test_no_approvals_module_page_tab_or_tool(self):
        self.assertFalse((PACKAGE_DIR / "approvals.py").exists())
        self.assertEqual([], list(WEB_DIR.rglob("approvals.html")))
        self.assertNotIn("approvals", [key for _, _, key in nav.items()])
        names = {tool["name"] for tool in mcp_server.TOOLS}
        self.assertFalse(names & {"approvals_list", "approval_get", "approval_create", "approval_mark_posted"})
        self.assertIn("ops_schedule", names)
        self.assertNotIn("/api/approvals", (PACKAGE_DIR / "serving" / "serve.py").read_text())


class PageTest(unittest.TestCase):
    PAGE = web_assets.PAGES["scripts"].read_text()

    def test_page_offers_the_schedule_controls_without_native_popups(self):
        for needle in ('id="mode-filter"', "/api/scripts/schedule", "CaddieConfirm.prompt", "Run now",
                       "/api/scripts/log?run="):
            self.assertTrue(needle in self.PAGE, needle)
        self.assertIsNone(re.search(r"(?<![.\w])(alert|confirm|prompt)\(", self.PAGE))

    def test_mcp_state_lists_automatic_scripts(self):
        text = mcp_server.format_state({"repo": "/r", "runs": [], "scripts": [
            {"id": "post", "name": "Post", "env": "Local", "group": "Social", "service": False, "confirm": True,
             "options": [], "mode": "automatic", "enabled": False, "schedule_error": "",
             "schedule_words": "13:00 and 21:00 Cairo, every day", "next_run": None,
             "last_scheduled": {"outcome": "missed", "count": 2, "slot": time.time(), "note": "the console was not running"}},
        ]})
        self.assertIn("AUTOMATIC", text)
        self.assertIn("13:00 and 21:00 Cairo, every day  PAUSED", text)
        self.assertIn("missed 2 slot(s)", text)
        self.assertIn("automatic, paused", text)


if __name__ == "__main__":
    unittest.main()
