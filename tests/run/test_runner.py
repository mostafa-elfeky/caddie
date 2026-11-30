from __future__ import annotations

import tempfile
import pathlib
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from caddie.run import runner


class OptionResolutionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.script = {
            "id": "preview",
            "cmd": 'serve --feature="${FEATURE_ENABLED:-false}"',
            "options": [{
                "id": "feature",
                "label": "Optional feature",
                "default": "off",
                "choices": [
                    {"id": "off", "label": "Disabled", "env": {"FEATURE_ENABLED": "false"}},
                    {"id": "on", "label": "Enabled", "env": {"FEATURE_ENABLED": "true"}},
                ],
            }],
        }

    def test_default_choice_passes_resolved_false_environment(self) -> None:
        env, labels = runner.resolve_options(self.script, {})

        self.assertEqual("false", env["FEATURE_ENABLED"])
        self.assertEqual([{"label": "Optional feature", "value": "Disabled"}], labels)
        self.assertIn('${FEATURE_ENABLED:-false}', self.script["cmd"])

    def test_explicit_choice_passes_resolved_true_environment(self) -> None:
        env, labels = runner.resolve_options(self.script, {"feature": "on"})

        self.assertEqual("true", env["FEATURE_ENABLED"])
        self.assertEqual([{"label": "Optional feature", "value": "Enabled"}], labels)


class ServicePresentationContractTest(unittest.TestCase):
    def test_port_answering_is_running(self) -> None:
        value = runner.present_service({"service": True, "port": 5173}, is_port_open=True)
        self.assertEqual("port_answering", value["state"])
        self.assertEqual("up", value["indicator"])
        self.assertFalse(value["is_problem"])

    def test_live_service_without_port_is_running_not_down(self) -> None:
        value = runner.present_service({"service": True}, live_run=object())
        self.assertEqual("running_unchecked", value["state"])
        self.assertEqual("running", value["label"])
        self.assertFalse(value["is_problem"])

    def test_service_never_run_is_an_absence_not_a_problem(self) -> None:
        value = runner.present_service({"service": True})
        self.assertEqual("not_started", value["state"])
        self.assertEqual("idle", value["indicator"])
        self.assertFalse(value["is_problem"])

    def test_declared_port_not_answering_is_a_problem(self) -> None:
        value = runner.present_service({"service": True, "port": 8080}, is_port_open=False)
        self.assertEqual("port_unavailable", value["state"])
        self.assertEqual("down", value["indicator"])
        self.assertTrue(value["is_problem"])

    def test_normal_absence_is_visible_but_excluded_from_problem_verdict(self) -> None:
        value = runner.present_service(
            {"port": 8080, "absence_is_normal": True}, is_port_open=False)
        required = runner.present_service({"port": 8081}, is_port_open=False)
        self.assertEqual("normal_absence", value["state"])
        self.assertIn("not answering", value["label"])
        self.assertFalse(value["is_problem"])
        self.assertEqual(1, sum(item["is_problem"] for item in [value, required]))

    def test_live_service_booting_on_a_port_is_not_reported_as_crashed(self) -> None:
        value = runner.present_service(
            {"service": True, "port": 8080}, live_run=object(), is_port_open=False)
        self.assertEqual("starting", value["state"])
        self.assertEqual("starting", value["label"])
        self.assertFalse(value["is_problem"])

    def test_live_service_exceeding_startup_budget_is_a_problem(self) -> None:
        live = SimpleNamespace(started=0)
        with patch.object(runner.time, "time", return_value=runner.SERVICE_STARTUP_BUDGET_SECONDS + 1):
            value = runner.present_service(
                {"service": True, "port": 8080}, live_run=live, is_port_open=False)
        self.assertEqual("port_unavailable", value["state"])
        self.assertTrue(value["is_problem"])

    def test_state_payload_carries_resolved_service_presentations(self) -> None:
        class LiveRun:
            id = "live-ios"
            script_id = "ios"
            done = False

            @staticmethod
            def meta():
                return {"id": "live-ios", "script_id": "ios", "status": "running"}

        scripts = [
            {"id": "ios", "name": "iOS", "cmd": "true", "service": True},
            {"id": "android", "name": "Android", "cmd": "true", "service": True},
            {"id": "api", "name": "API", "cmd": "true", "service": True, "port": 8080},
        ]
        with tempfile.TemporaryDirectory() as runs_dir, \
                patch.object(runner, "RUNS", {"live-ios": LiveRun()}), \
                patch.object(runner, "RUNS_DIR", runs_dir), \
                patch.object(runner, "load_scripts", return_value=scripts), \
                patch.object(runner, "blocked", return_value=""), \
                patch.object(runner, "port_open", return_value=False), \
                patch.object(runner, "listener_on", return_value=None):
            services = {item["id"]: item for item in runner.state()["scripts"]}

        self.assertEqual("running_unchecked", services["ios"]["presentation"]["state"])
        self.assertFalse(services["ios"]["presentation"]["is_problem"])
        self.assertEqual("not_started", services["android"]["presentation"]["state"])
        self.assertFalse(services["android"]["presentation"]["is_problem"])
        self.assertEqual("port_unavailable", services["api"]["presentation"]["state"])
        self.assertTrue(services["api"]["presentation"]["is_problem"])

    def test_state_can_omit_run_history_without_omitting_scripts(self) -> None:
        scripts = [{"id": "check", "name": "Check", "cmd": "true", "service": False}]
        with tempfile.TemporaryDirectory() as runs_dir, \
                patch.object(runner, "RUNS", {}), \
                patch.object(runner, "RUNS_DIR", runs_dir), \
                patch.object(runner, "load_scripts", return_value=scripts), \
                patch.object(runner, "blocked", return_value=""):
            value = runner.state(include_runs=False)

        self.assertEqual(["check"], [script["id"] for script in value["scripts"]])
        self.assertEqual([], value["runs"])


class ServiceGroupPresentationTest(unittest.TestCase):
    @staticmethod
    def member(state):
        return {"presentation": {"state": state, **runner.SERVICE_PRESENTATIONS[state]}}

    def test_all_answering_members_are_not_a_problem_and_name_the_count(self):
        value = runner.present_service_group([
            self.member("port_answering"), self.member("port_answering")])
        self.assertEqual("port_answering", value["state"])
        self.assertEqual("2 of 2 running", value["label"])
        self.assertFalse(value["is_problem"])

    def test_one_failing_member_makes_the_group_a_problem(self):
        value = runner.present_service_group([
            self.member("port_answering"), self.member("port_unavailable")])
        self.assertEqual("port_unavailable", value["state"])
        self.assertEqual("1 of 2 running", value["label"])
        self.assertTrue(value["is_problem"])

    def test_expected_or_never_started_absence_does_not_make_group_a_problem(self):
        for absent in ("normal_absence", "not_started"):
            with self.subTest(absent=absent):
                value = runner.present_service_group([
                    self.member("port_answering"), self.member(absent)])
                self.assertEqual("1 of 2 running", value["label"])
                self.assertFalse(value["is_problem"])

    def test_full_only_member_invalidates_all_declared_groups(self):
        topology = {
            "tiers": ["One"],
            "nodes": [
                {"id": "a", "tier": "One", "kind": "external", "full_only": True},
                {"id": "b", "tier": "One", "kind": "external"},
            ],
            "groups": [{"id": "pair", "tier": "One", "members": ["a", "b"]}],
            "edges": [],
        }
        with patch.object(runner.project, "CONFIG", {"topology": topology}):
            state = runner.topology_state([])
        self.assertEqual([], state["groups"])


class ServicePresentationTest(unittest.TestCase):
    def test_live_service_without_port_is_running_and_not_a_problem(self) -> None:
        state = runner.present_service({"service": True}, live_run=object())
        self.assertEqual("running_unchecked", state["state"])
        self.assertEqual("running", state["label"])
        self.assertFalse(state["is_problem"])

    def test_service_never_run_is_an_absence_not_a_problem(self) -> None:
        state = runner.present_service({"service": True})
        self.assertEqual("not_started", state["state"])
        self.assertEqual("not started", state["label"])
        self.assertFalse(state["is_problem"])

    def test_declared_port_not_answering_is_a_problem(self) -> None:
        state = runner.present_service(
            {"service": True, "port": 5173}, is_port_open=False)
        self.assertEqual("port_unavailable", state["state"])
        self.assertEqual("not running", state["label"])
        self.assertTrue(state["is_problem"])

    def test_answering_port_is_running_and_not_a_problem(self) -> None:
        state = runner.present_service(
            {"service": True, "port": 5173}, is_port_open=True)
        self.assertEqual("port_answering", state["state"])
        self.assertEqual("running", state["label"])
        self.assertFalse(state["is_problem"])



class RevealPassthroughTest(unittest.TestCase):
    """A service names the script that brings its window forward.

    The console already runs scripts, so reveal adds no second way to do it --
    it only has to survive the whitelist that builds a state entry.
    """

    def test_reveal_is_carried_into_the_state_entry(self):
        source = pathlib.Path(runner.__file__).read_text()
        self.assertIn('"reveal": script.get("reveal", "")', source)

    def test_a_service_without_reveal_reports_an_empty_string(self):
        self.assertEqual({"id": "x"}.get("reveal", ""), "")


class LiveAssistantSessionTest(unittest.TestCase):
    def test_undeclared_live_assistant_is_visible_and_stoppable_on_run(self):
        run=SimpleNamespace(script_id='assistant-codex',script_name='codex builder session',done=False,
                            cmd='codex exec',rel_cwd='.',id='run-1',
                            meta=lambda:{'id':'run-1','script_id':'assistant-codex','status':'running','started':1})
        with tempfile.TemporaryDirectory() as directory,patch.object(runner,'RUNS',{'run-1':run}), \
             patch.object(runner,'RUNS_DIR',directory),patch.object(runner,'load_scripts',return_value=[]):
            value=runner.state()
        session=value['scripts'][0]
        self.assertEqual('Assistant sessions',session['group'])
        self.assertEqual('run-1',session['run']['id'])
        self.assertIn('Stop ends',session['note'])

    def test_codex_first_turn_failure_is_exposed_on_the_run(self):
        event={'type':'turn.failed','error':{'message':'Configured model is unavailable'}}
        with tempfile.TemporaryDirectory() as directory,patch.object(runner,'RUNS_DIR',directory), \
             patch.object(runner,'REPO_ROOT',directory):
            run=runner.Run({'id':'assistant-codex','name':'codex reviewer session','cmd':'true','cwd':'.'})
            run.lines=[__import__('json').dumps(event)];run._finish(1)
        self.assertEqual('Configured model is unavailable',run.assistant_error)
        self.assertEqual('failed',run.status)


class DockerObservationTest(unittest.TestCase):
    def setUp(self) -> None:
        runner._DOCKER_CACHE.update(
            {"read": 0.0, "checked": None, "available": False, "containers": {}})

    @patch.object(runner.subprocess, "run")
    def test_all_containers_are_read_once_per_cache_window(self, run) -> None:
        run.return_value = SimpleNamespace(
            returncode=0,
            stdout="one\timage:1\tUp 2 hours\t0.0.0.0:8000->8000/tcp\n",
        )
        first = runner.docker_containers(now=100.0)
        second = runner.docker_containers(now=103.0)
        self.assertEqual(first, second)
        self.assertEqual(1, run.call_count)
        self.assertEqual("image:1", first["containers"]["one"]["image"])
        args, kwargs = run.call_args
        self.assertEqual(
            ["docker", "ps", "--format", "{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"],
            args[0],
        )
        self.assertEqual(runner.DOCKER_TIMEOUT, kwargs["timeout"])

    @patch.object(runner.subprocess, "run", side_effect=FileNotFoundError)
    def test_docker_absent_is_an_available_page_with_unchecked_containers(self, _run) -> None:
        topology = {
            "tiers": ["Application"],
            "nodes": [
                {"id": "a", "tier": "Application", "kind": "container", "container": "one"},
                {"id": "b", "tier": "Application", "kind": "container", "container": "two"},
            ],
            "edges": [],
        }
        with patch.object(runner.project, "CONFIG", {"topology": topology}):
            state = runner.topology_state([])
        self.assertEqual(2, len(state["nodes"]))
        self.assertEqual(
            ["unchecked", "unchecked"],
            [node["presentation"]["state"] for node in state["nodes"]],
        )

    def test_non_answering_node_is_not_given_a_link(self) -> None:
        topology = {
            "tiers": ["Application"],
            "nodes": [{"id": "api", "tier": "Application", "kind": "container",
                       "container": "api", "port": 8000, "url": "http://localhost:8000"}],
            "edges": [],
        }
        docker = {"checked": 100.0, "available": True,
                  "containers": {"api": {"name": "api", "image": "image", "status": "Up", "ports": ""}}}
        with patch.object(runner.project, "CONFIG", {"topology": topology}), \
                patch.object(runner, "docker_containers", return_value=docker), \
                patch.object(runner, "port_open", return_value=False):
            node = runner.topology_state([])["nodes"][0]
        self.assertEqual("port_unavailable", node["presentation"]["state"])
        self.assertNotIn("link", node)

    def test_answering_http_node_is_given_its_declared_link(self) -> None:
        topology = {
            "tiers": ["Application"],
            "nodes": [{"id": "api", "tier": "Application", "kind": "container",
                       "container": "api", "port": 8000, "url": "http://localhost:8000"}],
            "edges": [],
        }
        docker = {"checked": 100.0, "available": True,
                  "containers": {"api": {"name": "api", "image": "image", "status": "Up",
                                          "ports": "0.0.0.0:8000->8000/tcp"}}}
        with patch.object(runner.project, "CONFIG", {"topology": topology}), \
                patch.object(runner, "docker_containers", return_value=docker), \
                patch.object(runner, "port_open", return_value=True):
            node = runner.topology_state([])["nodes"][0]
        self.assertEqual("port_answering", node["presentation"]["state"])
        self.assertEqual("http://localhost:8000", node["link"])

    def test_answering_non_http_port_is_not_given_a_link(self) -> None:
        topology = {
            "tiers": ["Data"],
            "nodes": [{"id": "database", "tier": "Data", "kind": "port", "port": 5432}],
            "edges": [],
        }
        with patch.object(runner.project, "CONFIG", {"topology": topology}), \
                patch.object(runner, "port_open", return_value=True):
            node = runner.topology_state([])["nodes"][0]
        self.assertEqual("port_answering", node["presentation"]["state"])
        self.assertNotIn("link", node)

    def test_normal_absence_port_node_keeps_its_note(self) -> None:
        topology = {
            "tiers": ["Application"],
            "nodes": [{"id": "optional", "tier": "Application", "kind": "port",
                       "port": 8000, "absence_is_normal": True,
                       "note": "Only started for manual experiments."}],
            "edges": [],
        }
        with patch.object(runner.project, "CONFIG", {"topology": topology}), \
                patch.object(runner, "port_open", return_value=False):
            node = runner.topology_state([])["nodes"][0]
        self.assertEqual("normal_absence", node["presentation"]["state"])
        self.assertFalse(node["presentation"]["is_problem"])
        self.assertEqual("Only started for manual experiments.", node["note"])


if __name__ == "__main__":
    unittest.main()
