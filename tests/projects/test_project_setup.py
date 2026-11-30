import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from caddie.ai import advisor
from caddie.projects import bootstrap
from caddie.projects import project_creation
from caddie.projects import project_registry
from caddie.projects import project_setup


class ProjectSetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.app = self.root/'app'; self.app.mkdir()
        self.environment = patch.dict('os.environ', {'CADDIE_PROJECTS_FILE':str(self.root/'registry.json')})
        self.environment.start(); self.addCleanup(self.environment.stop)

    def test_add_prepares_every_subsystem_and_discovers_without_executing(self):
        (self.app/'main.py').write_text('import sqlite3\nprint("hello")\n')
        (self.app/'index.html').write_text('<html><body>Project</body></html>')
        (self.app/'package.json').write_text(json.dumps({'scripts':{'test':'touch MUST_NOT_RUN'}}))
        events = []
        added = project_registry.add_project(str(self.app),'Example',lambda *args:events.append(args))
        self.assertEqual([key for key,_ in project_setup.STEPS], [key for key,state,_ in events if state=='done'])
        for name in ('AGENTS.md','CLAUDE.md'):
            self.assertIn('Direct user conversations start as Qaid',(self.app/name).read_text())
        report = project_setup.read(self.app)
        self.assertEqual(added['identity'],report['identity'])
        self.assertGreaterEqual(report['architecture']['inspected_code_files'],2)
        self.assertIn('Python',[item['name'] for item in report['architecture']['source_groups']])
        self.assertEqual(1,len(report['commands']['suggested']))
        self.assertFalse((self.app/'MUST_NOT_RUN').exists())
        for path in ['var/workspace.sqlite3','var/cases.json','var/cases.csv','scripts/scripts.json','board/cards']:
            self.assertTrue((self.app/'.console'/path).exists(),path)
        scripts = self.app/'.console/scripts/scripts.json'
        scripts.write_text(json.dumps({'scripts':[{'id':'mine','name':'Mine','cmd':'echo preserved'}]}))
        before = scripts.read_bytes()
        project_registry.add_project(str(self.app),'Ignored rename')
        self.assertEqual(before,scripts.read_bytes())
        self.assertEqual('Example',bootstrap.identity(self.app)['name'])

    def test_scanner_includes_caddie_when_caddie_is_the_selected_project(self):
        source = self.app/'serve.py';source.write_text('from http.server import HTTPServer\n')
        with patch.object(advisor,'ENGINE_HOME',self.app), patch.object(advisor.project,'ROOT',self.app):
            self.assertFalse(advisor._engine_source(source,self.app))
            result = advisor.inspect_stack()
        self.assertEqual(1,result['inspected_code_files'])
        self.assertEqual('Python',result['source_groups'][0]['name'])

    def test_failed_folder_reports_the_failed_step_without_creating_data(self):
        jobs = project_creation.CreationJobs()
        self.addCleanup(jobs.pool.shutdown,wait=True)
        job = jobs.start(str(self.root/'missing'),'Missing')
        for _ in range(100):
            job=jobs.get(job['id'])
            if job['status']!='running':break
            time.sleep(.01)
        self.assertEqual('error',job['status'])
        self.assertEqual('error',job['steps'][0]['state'])
        self.assertTrue(all(step['state']=='pending' for step in job['steps'][1:]))
        self.assertFalse((self.root/'missing').exists())

    def test_background_creation_reports_all_real_steps(self):
        jobs = project_creation.CreationJobs()
        self.addCleanup(jobs.pool.shutdown,wait=True)
        job = jobs.start(str(self.app),'Example')
        for _ in range(300):
            job=jobs.get(job['id'])
            if job['status']!='running':break
            time.sleep(.01)
        self.assertEqual('done',job['status'],job.get('error'))
        self.assertTrue(all(step['state']=='done' for step in job['steps']))
        self.assertEqual(str(self.app),job['project']['root'])
