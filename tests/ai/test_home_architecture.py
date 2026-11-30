from pathlib import Path
import json
import subprocess
import unittest
from unittest.mock import patch

from caddie.ai import advisor
from work.test_workspace import WorkspaceCase
from caddie import PACKAGE_DIR, WEB_DIR
from caddie.serving import web_assets


HOME = web_assets.PAGES["home"].read_text()
SERVE = (PACKAGE_DIR / "serving" / "serve.py").read_text()


class HomeArchitectureStateTest(unittest.TestCase):
    def test_recorded_requirements_drive_no_code_setup_state(self):
        source = HOME[HOME.index("function architectureState"):HOME.index("function architectureQuestions")]
        cases = [
            {"has_application": False, "requirements": None, "needs_reassessment": False},
            {"has_application": False, "requirements": {"revision": 1}, "needs_reassessment": False},
            {"has_application": True, "requirements": None, "needs_reassessment": False},
            {"has_application": True, "requirements": {"revision": 1}, "needs_reassessment": True},
            {"has_application": False, "requirements": {"revision": 2}, "needs_reassessment": True},
        ]
        script = source + "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(architectureState)));"
        states = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(["setup", "assessed", "current", "current", "reassess"], states)

    def test_home_has_inventory_action_and_empty_folder_wizard(self):
        self.assertIn('id="analyse-architecture"', HOME)
        self.assertIn('id="architecture-dialog"', HOME)
        self.assertIn("item.frameworks", HOME)
        self.assertIn("item.path || item.file", HOME)
        self.assertIn("What does your app need to do?", HOME)
        self.assertIn("Your architecture starting point", HOME)
        self.assertIn('class="architecture-answers"', HOME)
        self.assertIn("currentId: current?.id", HOME)
        self.assertIn("$('topology').hidden = true", HOME)
        self.assertIn('id="architecture-decision"', HOME)
        self.assertIn("/api/v1/architecture/decision.select", HOME)

    def test_home_analysis_is_explicit_cached_stale_aware_and_task_reviewed(self):
        self.assertIn("purpose:'architecture_analysis'", HOME)
        self.assertIn("/api/agent/cancel", HOME)
        self.assertIn('id="architecture-elapsed"', HOME)
        self.assertIn("ConsoleIcons.icon('stop')", HOME)
        self.assertIn('id="architecture-analysis-cancel" disabled', HOME)
        self.assertIn("current.architecture.analysis", HOME)
        self.assertIn("analysis.freshness", HOME)
        self.assertIn("computed at <code>", HOME)
        self.assertIn('id="architecture-task-form"', HOME)
        self.assertIn("/api/v1/architecture/problem.task.create", HOME)
        self.assertIn("What the analysis read", HOME)
        self.assertIn("Connect an assistant in Settings", HOME)

    def test_studio_redirects_and_is_not_packaged(self):
        self.assertIn("if path == '/studio':", SERVE)
        self.assertIn("self.send_header('Location', '/')", SERVE)
        self.assertEqual([], list(WEB_DIR.rglob("studio.html")))
        self.assertNotIn("'studio.html'", (PACKAGE_DIR / "reference" / "public_package.py").read_text())


class ArchitectureDetectionTest(WorkspaceCase):
    def test_empty_folder_is_setup_but_source_file_is_an_application(self):
        self.assertFalse(advisor.get_state()["has_application"])
        (self.root / "main.py").write_text("print('hello')\n")
        self.assertTrue(advisor.get_state()["has_application"])


class ArchitectureAnalysisTest(WorkspaceCase):
    def result(self):
        return {'proposed_architecture':{'summary':'Keep clear client, application, and data boundaries.',
            'components':[{'name':'Flutter app','responsibility':'Mobile client','repository_paths':['apps/mobile/pubspec.yaml']},
                          {'name':'Spring Boot service','responsibility':'Application API','repository_paths':['services/api/build.gradle']},
                          {'name':'Python services','responsibility':'Search and relevance','repository_paths':['services/search/app.py']}],
            'data_flow':['Clients call the API.'],'boundaries':['The API owns durable writes.']},
            'problems':[{'id':'topology-drift','rank':1,'title':'Topology drift','what':'The declaration and implementation disagree.',
                'where':[{'path':'.console/config.json','evidence':'A declared edge has no matching client.'}],
                'why_it_matters':'Operators can diagnose the wrong path.','severity':'high','confidence':'high',
                'confidence_reason':'Both declarations were included.','how_to_verify':'Trace every declared edge against a real request.'}]}

    def setUp(self):
        super().setUp()
        (self.root/'apps/mobile').mkdir(parents=True)
        (self.root/'apps/mobile/pubspec.yaml').write_text('dependencies:\n  flutter:\n    sdk: flutter\n')
        (self.root/'services/api').mkdir(parents=True)
        (self.root/'services/api/build.gradle').write_text("plugins { id 'org.springframework.boot' version '3' }\n")
        (self.root/'services/search').mkdir(parents=True)
        (self.root/'services/search/app.py').write_text('from fastapi import FastAPI\napp = FastAPI()\n')

    def test_explicit_analysis_is_structured_read_only_cached_and_scoped(self):
        captured={}
        def ask(prompt,schema,client,write=False,model=None,control=None):
            captured.update(prompt=prompt,schema=schema,client=client,write=write,model=model)
            return self.result()
        with patch.object(advisor.agent,'ask',side_effect=ask), \
             patch.object(advisor.project,'assistant_model',return_value='claude-saved'):
            result=advisor.mutate('analysis.run',{},'user')
        self.assertFalse(captured['write'])
        self.assertEqual('claude-saved',captured['model'])
        self.assertIs(captured['schema'],advisor.ANALYSIS_SCHEMA)
        self.assertLessEqual(len(captured['prompt']),advisor.ANALYSIS_PROMPT_BUDGET)
        self.assertIn('apps/mobile/pubspec.yaml',captured['prompt'])
        cached=advisor.get_state()['analysis']
        self.assertEqual(result['revision'],cached['revision'])
        self.assertEqual('current',cached['freshness'])
        self.assertGreater(cached['input']['advisor_inspected_files'],0)
        self.assertIn('budget',cached['input'])

    def test_changed_source_marks_cached_analysis_stale_without_recomputing(self):
        with patch.object(advisor.agent,'ask',return_value=self.result()) as ask:
            advisor.mutate('analysis.run',{},'user')
            (self.root/'services/search/app.py').write_text('changed = True\n')
            cached=advisor.get_state()['analysis']
        self.assertEqual(1,ask.call_count)
        self.assertEqual('stale',cached['freshness'])
        self.assertEqual(1,cached['files_changed_since'])

    def test_incomplete_matching_fingerprints_are_current_not_stale(self):
        with patch.object(advisor.agent,'ask',return_value=self.result()):
            analysis=advisor.mutate('analysis.run',{},'user')
        incomplete={**analysis['snapshot'],'complete':False}
        with patch.object(advisor.w,'snapshot',return_value=incomplete):
            cached=advisor._analysis_state({**analysis,'snapshot':incomplete})
        self.assertEqual('current',cached['freshness'])
        self.assertEqual(0,cached['files_changed_since'])

    def test_incomplete_zero_change_count_with_another_revision_is_unknown(self):
        with patch.object(advisor.agent,'ask',return_value=self.result()):
            analysis=advisor.mutate('analysis.run',{},'user')
        previous={**analysis['snapshot'],'complete':False}
        current={**previous,'revision':'another-revision'}
        with patch.object(advisor.w,'snapshot',return_value=current):
            cached=advisor._analysis_state({**analysis,'snapshot':previous})
        self.assertEqual('stale_or_unknown',cached['freshness'])
        self.assertEqual(0,cached['files_changed_since'])

    def test_problem_task_is_reviewed_todo_and_duplicate_safe(self):
        created=[]
        with patch.object(advisor.agent,'ask',return_value=self.result()):
            analysis=advisor.mutate('analysis.run',{},'user')
        def create(title,**values):
            card={'id':'T-9','title':title,'notes':values['notes'],'status':values['status']};created.append(card);return card
        cards={'tasks':[]}
        with patch.object(advisor.tasks,'create',side_effect=create), patch.object(advisor.tasks,'read',return_value=cards):
            card=advisor.mutate('problem.task.create',{**self.ident,'analysis_revision':analysis['revision'],'problem_id':'topology-drift',
                'title':'Review topology','notes':'Problem details','outcome':'Trace every edge'},'user')
            cards['tasks']=[created[0]]
            duplicate=advisor.mutate('problem.task.create',{**self.ident,'analysis_revision':analysis['revision'],'problem_id':'topology-drift',
                'title':'Again','notes':'Again','outcome':'Again and again'},'user')
        self.assertEqual('todo',created[0]['status'])
        self.assertIn('How will you know it works: Trace every edge',created[0]['notes'])
        self.assertTrue(duplicate['duplicate'])


if __name__ == "__main__":
    unittest.main()
