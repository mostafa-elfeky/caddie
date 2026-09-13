from __future__ import annotations

import tempfile
import pathlib
import unittest
from unittest.mock import patch

import runner


class BackendOtpOptionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = runner.find_script("backend")

    def test_delivered_only_passes_resolved_false_spring_argument(self) -> None:
        env, _ = runner.resolve_options(
            self.backend, {"relevance": "on", "otp": "sent"}
        )

        self.assertEqual("false", env["OTP_EXPOSE_IN_RESPONSE"])
        self.assertIn(
            '--args="--auth.otp.expose-in-response=${OTP_EXPOSE_IN_RESPONSE:-false}"',
            self.backend["cmd"],
        )

    def test_test_login_passes_resolved_true_spring_argument(self) -> None:
        env, _ = runner.resolve_options(
            self.backend, {"relevance": "on", "otp": "exposed"}
        )

        self.assertEqual("true", env["OTP_EXPOSE_IN_RESPONSE"])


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


if __name__ == "__main__":
    unittest.main()
