import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest

from caddie.serving import nav
from caddie.core import project
from caddie import PACKAGE_DIR
from caddie.serving import web_assets


SETTINGS = web_assets.PAGES["settings"].read_text()
SKILLS = web_assets.PAGES["skills"].read_text()
SERVE = (PACKAGE_DIR / "serving" / "serve.py").read_text()


class SettingsPageTest(unittest.TestCase):
    def test_settings_is_a_gear_outside_navigation_and_served_as_a_static_page(self):
        self.assertNotIn(("/settings", "Settings", "settings"), nav.ITEMS)
        self.assertIn('class="settings on"', nav.bar("settings"))
        self.assertIn("if path == '/settings':", SERVE)
        self.assertIn("web_assets.PAGES['settings'], 'settings'", SERVE)
        self.assertEqual(1, SETTINGS.count("<!--NAV-->"))
        self.assertIn("ConsoleNav.registerRefresh(", SETTINGS)
        self.assertIn('class="shell cshell"', SETTINGS)

    def test_settings_has_three_accessible_tabs(self):
        self.assertIn('role="tablist"', SETTINGS)
        for key, label in (("assistant", "Your assistant"), ("project", "This project"), ("runtime", "What runs where")):
            self.assertIn("tabButton('%s','%s'" % (key, label), SETTINGS)
            self.assertIn('id="settings-%s" role="tabpanel"' % key, SETTINGS)

    def test_empty_restore_preview_has_no_approval_action(self):
        self.assertIn("review('Nothing to restore'", SETTINGS)
        self.assertIn("el('review-approve').hidden=!approve", SETTINGS)
        self.assertIn("if(!preview.changes.length)", SETTINGS)

    def test_one_assistant_selector_replaces_workspace_selectors(self):
        self.assertEqual(1, SETTINGS.count('name="assistant_client"'))
        self.assertNotIn("const CLIENT='codex'", SKILLS)
        self.assertIn("state.client==='claude'?'claude-code':'codex'", SKILLS)

    def test_assistant_proof_streams_resumes_and_cancels_without_a_key_field(self):
        for marker in ('/api/agent/start', '/api/agent/stream?call=', '/api/agent/cancel',
                       'assistantSessions[values.agent_client]', "ConsoleIcons.icon('stop')"):
            self.assertIn(marker, SETTINGS)
        self.assertIn("state.clients.filter(client=>client.available&&client.authenticated)", SETTINGS)
        self.assertIn('No assistant CLI is authenticated', SETTINGS)
        self.assertNotIn('api_key', SETTINGS.lower())
        self.assertNotIn('apikey', SETTINGS.lower())

    def test_effective_model_and_live_readiness_are_visible_before_use(self):
        self.assertIn("api('model.status'", SETTINGS)
        self.assertIn('data-model-readiness', SETTINGS)
        self.assertIn('effective_model', SETTINGS)
        self.assertIn("'Ready':'Problem'", SETTINGS)
        self.assertIn('uses your authenticated CLI and account', SETTINGS)
        self.assertIn("form.elements.assistant_model.value=''", SETTINGS)

    def test_settings_keeps_advanced_launch_fields_and_real_restore_control(self):
        self.assertIn("Team sessions", SETTINGS)
        self.assertIn('name="team_role"', SETTINGS)
        self.assertIn("refreshWorkflow", SETTINGS)
        for name in ('name="executable"', 'name="assistant_model"', 'name="resume_session"', 'name="budget_usd"'):
            self.assertIn(name, SETTINGS)
        self.assertIn("Save a restore point", SETTINGS)
        self.assertIn("restore-point.create", SETTINGS)
        self.assertIn("restore-point.preview", SETTINGS)
        self.assertNotIn("Switch projects", SETTINGS)
        self.assertNotIn("not available in this round", SETTINGS)
        self.assertNotIn('name="paths"', SETTINGS)
        self.assertNotIn('name="snapshot_paths"', SETTINGS)
        self.assertIn("They are intentionally edited", SETTINGS.replace("These structures are intentionally edited", "They are intentionally edited"))

    def test_refresh_dirty_check_ignores_transient_launch_fields(self):
        self.assertIn("function hasPendingSettings()", SETTINGS)
        self.assertIn("['name','prod_base_url','logs_inbox','docs_root'].some", SETTINGS)
        self.assertNotIn("document.addEventListener('input',()=>{dirty=true})", SETTINGS)

    def test_launch_reports_first_turn_failure_where_it_started(self):
        self.assertIn('async function watchLaunch(runId)', SETTINGS)
        self.assertIn("run.status==='failed'", SETTINGS)
        self.assertIn('run.assistant_error', SETTINGS)
        self.assertIn('Assistant session is running. Open Run to stop it.', SETTINGS)


class SettingsPersistenceTest(unittest.TestCase):
    def fixture(self, root):
        data = root / ".console"
        data.mkdir()
        source = '''{
  "//": "top comment",
  "name": "Fixture",
  "prod": {
    "//": "production comment",
    "base_url": "https://old.example",
    "checks": [{"path": "/health"}]
  },
  "logs": {"//": "log comment", "inbox": "logs/inbox"},
  "docs": {"root": "docs", "pinned": ["README.md"]},
  "topology": {"nodes": [{"id": "api"}], "edges": []}
}
'''
        path = data / "config.json"
        path.write_text(source)
        return path, source

    def test_save_replaces_only_changed_token_and_preserves_comment_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, source = self.fixture(root)
            real_root, real_file = project.ROOT, project.CONFIG_FILE
            try:
                with patch.object(project, "ROOT", root), patch.object(project, "CONFIG_FILE", path):
                    project.reload_config()
                    result = project.save_settings({"prod_base_url": "https://new.example"})
                    self.assertEqual(["prod_base_url"], result["changed"])
                    self.assertFalse(result["restart_required"])
                    expected = source.replace('"base_url": "https://old.example"', '"base_url": "https://new.example"')
                    self.assertEqual(expected, path.read_text())
                    self.assertIn('"//": "production comment"', path.read_text())
            finally:
                with patch.object(project, "ROOT", real_root), patch.object(project, "CONFIG_FILE", real_file):
                    project.reload_config()

    def test_new_assistant_choice_is_added_without_reformatting_existing_config(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, source = self.fixture(root)
            real_root, real_file = project.ROOT, project.CONFIG_FILE
            try:
                with patch.object(project, "ROOT", root), patch.object(project, "CONFIG_FILE", path):
                    project.reload_config()
                    project.save_settings({"assistant_client": "claude"})
                    saved = path.read_text()
                    self.assertEqual("claude", json.loads(saved)["assistant_client"])
                    expected=source.replace('\n}\n', ',\n  "assistant_client": "claude"\n}\n')
                    self.assertEqual(expected,saved)
                    self.assertIn('"//": "top comment"', saved)
            finally:
                with patch.object(project, "ROOT", real_root), patch.object(project, "CONFIG_FILE", real_file):
                    project.reload_config()

    def test_assistant_model_is_saved_once_and_blank_preserves_cli_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, _ = self.fixture(root)
            real_root, real_file = project.ROOT, project.CONFIG_FILE
            try:
                with patch.object(project, "ROOT", root), patch.object(project, "CONFIG_FILE", path):
                    project.reload_config()
                    project.save_settings({"assistant_model": "claude-sonnet-test"})
                    self.assertEqual("claude-sonnet-test", project.assistant_model())
                    project.save_settings({"assistant_model": ""})
                    self.assertEqual("", project.assistant_model())
            finally:
                with patch.object(project, "ROOT", real_root), patch.object(project, "CONFIG_FILE", real_file):
                    project.reload_config()

    def test_switching_assistant_clears_the_previous_clients_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, _ = self.fixture(root)
            real_root, real_file = project.ROOT, project.CONFIG_FILE
            try:
                with patch.object(project, "ROOT", root), patch.object(project, "CONFIG_FILE", path):
                    project.reload_config()
                    project.save_settings({"assistant_model": "gpt-saved"})
                    result = project.save_settings({"assistant_client": "claude", "assistant_model": "gpt-saved"})
                    self.assertEqual(["assistant_client", "assistant_model"], result["changed"])
                    self.assertEqual("claude", project.assistant_client())
                    self.assertEqual("", project.assistant_model())
            finally:
                with patch.object(project, "ROOT", real_root), patch.object(project, "CONFIG_FILE", real_file):
                    project.reload_config()

    def test_project_paths_and_production_origin_are_validated(self):
        with self.assertRaisesRegex(ValueError, "relative paths"):
            project.save_settings({"docs_root": "../outside"})
        with self.assertRaisesRegex(ValueError, "relative paths"):
            project.save_settings({"logs_inbox": "."})
        with self.assertRaisesRegex(ValueError, "http\(s\) origin"):
            project.save_settings({"prod_base_url": "https://user:secret@example.com/path"})


if __name__ == "__main__":
    unittest.main()
