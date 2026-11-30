from pathlib import Path
import unittest
from unittest.mock import patch

from caddie.ai import advisor
from caddie.clients import console_app
from work.test_workspace import WorkspaceCase
from caddie.work import workspace as w
from caddie.serving import web_assets


class RetiredWorkspaceEndpointTest(WorkspaceCase):
    def unknown_action(self, action):
        with self.assertRaisesRegex(ValueError, 'Unknown workspace action'):
            self.call(action, task_id='T-1')

    def unknown_read(self, section, args=None):
        with self.assertRaisesRegex(ValueError, 'Unknown'):
            w.read(section, args or {})

    def test_question_ask_is_gone(self): self.unknown_action('question.ask')
    def test_question_answer_is_gone(self): self.unknown_action('question.answer')
    def test_question_supersede_is_gone(self): self.unknown_action('question.supersede')
    def test_check_template_is_gone(self): self.unknown_action('check.template')
    def test_check_propose_is_gone(self): self.unknown_action('check.propose')
    def test_check_record_is_gone(self): self.unknown_action('check.record')
    def test_review_submit_is_gone(self): self.unknown_action('review.submit')
    def test_handoff_add_is_gone(self): self.unknown_action('handoff.add')
    def test_check_templates_are_gone(self): self.unknown_read('templates')
    def test_browser_event_feed_is_gone(self): self.unknown_read('events')
    def test_question_records_are_gone(self): self.unknown_read('records', {'kind':'question'})
    def test_check_records_are_gone(self): self.unknown_read('records', {'kind':'check'})
    def test_review_records_are_gone(self): self.unknown_read('records', {'kind':'review'})
    def test_handoff_records_are_gone(self): self.unknown_read('records', {'kind':'handoff'})


class RetiredArchitectureSetupTest(WorkspaceCase):
    def test_setup_read_is_gone(self):
        with self.assertRaisesRegex(ValueError, 'Unknown architecture section'):
            advisor.read('setup')

    def test_setup_apply_is_gone(self):
        with self.assertRaisesRegex(ValueError, 'Unknown architecture action'):
            advisor.mutate('setup.apply', self.ident)

    def test_direct_task_creation_does_not_create_a_shadow_check(self):
        with patch.object(console_app.tasks, 'create', return_value={'id':'T-2'}) as create, \
             patch.object(console_app.w, 'mutate') as mutate:
            result=console_app.mutate('project','task.create',{**self.ident,'title':'One','outcome':'Done'})
        self.assertEqual('T-2', result['id'])
        create.assert_called_once()
        mutate.assert_not_called()


class SessionStopSurfaceTest(unittest.TestCase):
    def test_run_rows_use_the_shared_stop_icon(self):
        source=web_assets.PAGES['scripts'].read_text()
        self.assertIn("ConsoleIcons.icon(live ? 'stop' : 'play')", source)
        self.assertIn("go.setAttribute('aria-label', live ? 'Stop' : 'Run')", source)

    def test_runner_header_wraps_its_action_toolbar(self):
        source=web_assets.PAGES['scripts'].read_text()
        header=source[source.index('main > header {'):source.index('main > header .heading')]
        self.assertIn('flex-wrap: wrap', header)


if __name__ == '__main__': unittest.main()
