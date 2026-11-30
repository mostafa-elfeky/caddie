import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch
import unittest
from work.test_workspace import WorkspaceCase
from caddie.ai import supervised as s

class SupervisedCase(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.registry_patch=patch.dict(os.environ,{'CADDIE_PROJECTS_FILE':str(self.root/'registry.json')})
        self.registry_patch.start()
        self.addCleanup(self.registry_patch.stop)

    def mutate(self, action, **args): return s.mutate(action,{**self.ident,**args})
    def git(self,*args):
        return subprocess.run(['git','-C',str(self.root),*args],capture_output=True,text=True,check=True).stdout
    def init_git(self):
        self.git('init','-q');self.git('config','user.email','test@example.com');self.git('config','user.name','Test')
    def test_one_action_captures_and_restores_the_full_nonignored_tree(self):
        self.init_git();file=self.root/'script.sh';file.write_text('original');file.chmod(0o755)
        ignored=self.root/'ignored.log';ignored.write_text('before');(self.root/'.gitignore').write_text('*.log\n')
        self.git('add','.gitignore');self.git('commit','-qm','base')
        status=self.git('status','--porcelain')
        point=self.mutate('restore-point.create')
        self.assertEqual(status,self.git('status','--porcelain'))
        file.write_text('changed');file.chmod(0o644);(self.root/'new.txt').write_text('new');ignored.write_text('after')
        preview=s.read('restore-point.preview',{'id':point['id']})
        self.assertEqual({'new.txt','script.sh'},{item['path'] for item in preview['changes']})
        result=self.mutate('restore-point.restore',id=point['id'],digest=preview['digest'])
        self.assertEqual('original',file.read_text());self.assertEqual(0o755,file.stat().st_mode&0o777)
        self.assertFalse((self.root/'new.txt').exists());self.assertEqual('after',ignored.read_text())
        self.assertTrue(result['recovery_ref'].startswith(s.RECOVERY_REF+'/'))
    def test_restore_rejects_files_changed_after_preview(self):
        self.init_git();f=self.root/'app';f.write_text('one');saved=self.mutate('restore-point.create');f.write_text('two')
        preview=s.read('restore-point.preview',{'id':saved['id']});f.write_text('three')
        with self.assertRaisesRegex(ValueError,'changed'): self.mutate('restore-point.restore',id=saved['id'],digest=preview['digest'])
    def test_non_git_project_explains_requirement_and_internal_entry_point_works(self):
        state=s.restore_points_state();self.assertFalse(state['available']);self.assertIn('require',state['reason'].lower())
        self.init_git();(self.root/'app').write_text('one')
        self.assertEqual('assistant',s.create_restore_point(actor='assistant')['actor'])
    def test_approved_dock_file_change_is_restorable(self):
        self.init_git();target=self.root/'app.py';target.write_text('before');self.git('add','app.py');self.git('commit','-qm','base')
        script={'id':'change','name':'Change file','cmd':'change app.py','cwd':'.','env':'Local','confirm':False}
        class Run:
            def meta(self): return {'id':'run-1','script_id':'change','status':'running'}
        def start(*args,**kwargs): target.write_text('after');return Run(),''
        with patch.object(s.runner,'find_script',return_value=script),patch.object(s.runner,'start_script',side_effect=start):
            preview=s.dock_preview('script.run',{'script':'change'})
            changed=s.dock_execute('script.run',{'script':'change'},preview['digest'],'user')
        self.assertEqual('after',target.read_text())
        restore=s.read('restore-point.preview',{'id':changed['restore_point']['id']})
        self.mutate('restore-point.restore',id=changed['restore_point']['id'],digest=restore['digest'])
        self.assertEqual('before',target.read_text())
    def test_project_preview_initializes_only_after_confirmation_and_uses_a_project_path(self):
        target=self.root/'new-project';target.mkdir()
        preview=s.read('project.preview',{'root':str(target)})
        self.assertFalse(preview['initialized']);self.assertFalse((target/'.console').exists())
        with self.assertRaisesRegex(ValueError,'Confirm creation'):
            self.mutate('project.open',root=str(target),digest=preview['digest'],initialize=False)
        fake=type('Process',(),{'pid':4321})()
        with patch.object(s.subprocess,'Popen',return_value=fake):
            opened=self.mutate('project.open',root=str(target),digest=preview['digest'],initialize=True)
        self.assertTrue((target/'.console/config.json').is_file());self.assertNotIn('port',opened)
        self.assertEqual(s.project_registry.hub_url()+'/p/'+opened['id']+'/',opened['url'])
        self.assertTrue(opened['socket'].endswith('.sock'))
    def test_dependencies_validate_cycles_and_missing_nodes(self):
        scripts=[{'id':'one','cmd':'true','depends_on':['two']},{'id':'two','cmd':'true','depends_on':['one']}]
        with patch.object(s.runner,'load_scripts',return_value=scripts):
            with self.assertRaisesRegex(ValueError,'cycle'):s.read('workflow.preview',{'script':'one'})
        scripts[1]['depends_on']=['missing']
        with patch.object(s.runner,'load_scripts',return_value=scripts):
            with self.assertRaisesRegex(ValueError,'missing'):s.read('workflow.preview',{'script':'one'})

if __name__=='__main__':unittest.main()
