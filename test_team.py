import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import bootstrap
import console_app
import project_references
import team
import workspace as w

class TeamCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        bootstrap.initialize(self.root)
        self.patches = [patch.object(w.project,'ROOT',self.root), patch.object(w.project,'DATA',self.root/'.console')]
        for p in self.patches: p.start()
        self.ident = {k:w.identity()[k] for k in ('project_id','checkout_id')}
    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        self.tmp.cleanup()
    def save(self, roles=None, revision=0, **extra):
        return console_app.mutate('project','team.save', {**self.ident,'roles':roles if roles is not None else copy.deepcopy(team.DEFAULT_ROLES),'expected_revision':revision, **extra})
    def test_defaults_and_saved_roles_survive_reads(self):
        first = console_app.read('project','team')
        self.assertEqual(6,len(first['roles']))
        self.assertEqual('qaid',first['roles'][0]['id'])
        self.assertEqual(0,first['revision'])
        roles = first['roles']; roles[1].update(name='Sanad builder',agent='other',custom_agent='Local agent',responsibility='Build and attach evidence.')
        result = self.save(roles)
        self.assertEqual(1,result['revision'])
        self.assertEqual(roles,team.state()['roles'])
        with w.database() as conn:
            event = conn.execute('SELECT data FROM events ORDER BY cursor DESC LIMIT 1').fetchone()
            self.assertIn('team.save', event[0])
    def test_stale_missing_revision_and_identity_are_rejected(self):
        self.save()
        with self.assertRaisesRegex(ValueError,'Stale revision'): self.save()
        with self.assertRaisesRegex(ValueError,'revision'): self.save(revision=None)
        with self.assertRaisesRegex(ValueError,'identity mismatch'): self.save(project_id='different')
        with self.assertRaisesRegex(ValueError,'user action'):
            team.save({**self.ident,'roles':team.DEFAULT_ROLES,'expected_revision':1},'agent')
    def test_validation_preserves_existing_record(self):
        self.save()
        invalid = [[], [*copy.deepcopy(team.DEFAULT_ROLES[:-1]), copy.deepcopy(team.DEFAULT_ROLES[0])]]
        for field,value in [('name',' '),('responsibility','x'*601),('agent',[]),('agent','unknown'),('name','x'*81)]:
            roles=copy.deepcopy(team.DEFAULT_ROLES); roles[0][field]=value; invalid.append(roles)
        roles=copy.deepcopy(team.DEFAULT_ROLES); roles[0]['agent']='other'; invalid.append(roles)
        for roles in invalid:
            with self.subTest(roles=roles),self.assertRaises(ValueError): self.save(roles,1)
        self.assertEqual(1,team.state()['revision'])
    def test_project_isolation_and_custom_agent_clearing(self):
        roles=copy.deepcopy(team.DEFAULT_ROLES); roles[0].update(agent='codex',custom_agent='unused')
        self.save(roles)
        self.assertEqual('',team.state()['roles'][0]['custom_agent'])
        with tempfile.TemporaryDirectory() as second:
            root=Path(second); bootstrap.initialize(root)
            with patch.object(w.project,'ROOT',root),patch.object(w.project,'DATA',root/'.console'):
                state=team.state()
                self.assertEqual(0,state['revision'])
                self.assertEqual('any',state['roles'][0]['agent'])
        self.assertEqual('codex',team.state()['roles'][0]['agent'])
    def test_saving_does_not_start_any_agent(self):
        with patch('agent.stream') as stream, patch('agent.ask') as ask:
            self.save()
            stream.assert_not_called(); ask.assert_not_called()

    def test_model_and_effort_saved_and_included_in_state(self):
        roles=copy.deepcopy(team.DEFAULT_ROLES)
        roles[0].update(agent='claude',model='opus',effort='high')
        result=self.save(roles)
        self.assertEqual('opus',result['roles'][0]['model'])
        self.assertEqual('high',team.state()['roles'][0]['effort'])
        self.assertNotIn('model_options',team.state())
        self.assertTrue(console_app.read('project','team')['model_options'])

    def test_old_records_receive_defaults_without_changing_revision(self):
        roles=[{k:v for k,v in r.items() if k not in ('model','effort')} for r in copy.deepcopy(team.DEFAULT_ROLES)]
        with w.database() as conn: w.put(conn,'team','project',{'roles':roles})
        state=team.state()
        self.assertEqual(1,state['revision'])
        self.assertTrue(all(r['model']==r['effort']=='' for r in state['roles']))

    def test_old_client_does_not_erase_saved_preferences(self):
        roles=copy.deepcopy(team.DEFAULT_ROLES); roles[0].update(agent='claude',model='sonnet',effort='medium')
        self.save(roles)
        old=[{k:v for k,v in r.items() if k not in ('model','effort')} for r in roles]
        old[0]['name']='Lead'
        self.save(old,1)
        self.assertEqual('sonnet',team.state()['roles'][0]['model'])
        self.assertEqual('medium',team.state()['roles'][0]['effort'])

    def test_invalid_model_client_and_effort_pairs_are_rejected(self):
        for values in [dict(agent='codex',model='opus'),dict(agent='claude',model='haiku',effort='high'),
                       dict(agent='claude',model='opus',effort='ultra'),dict(model='x'*161),dict(model=[]),dict(effort='extreme')]:
            roles=copy.deepcopy(team.DEFAULT_ROLES);roles[0].update(values)
            with self.subTest(values=values),self.assertRaises(ValueError):self.save(roles)
        self.assertEqual(0,team.state()['revision'])

    def test_custom_models_preserve_exact_ids(self):
        roles=copy.deepcopy(team.DEFAULT_ROLES);roles[0].update(agent='other',custom_agent='Local client',model='my-model-v2',effort='low')
        self.save(roles)
        self.assertEqual('my-model-v2',team.state()['roles'][0]['model'])


class TeamInstructionsCase(unittest.TestCase):
    """TEAM.md follows every save, says when it does not, and can be brought up to date on request."""
    setUp, tearDown, save = TeamCase.setUp, TeamCase.tearDown, TeamCase.save
    def team_file(self): return self.root/project_references.TEAM
    def sync(self, actor='user'):
        return console_app.mutate('project','team.sync_instructions',dict(self.ident),actor)

    def test_save_writes_team_instructions_and_page_reports_them_current(self):
        roles=copy.deepcopy(team.DEFAULT_ROLES); roles[1].update(agent='claude',model='opus',effort='high')
        result=self.save(roles)
        self.assertEqual({'ok':True,'team':'updated','revision':1},{k:result['instruction_sync'][k] for k in ('ok','team','revision')})
        self.assertEqual('current',result['instructions']['state'])
        text=self.team_file().read_text()
        self.assertIn('(revision 1)',text); self.assertIn('Client: claude; model: opus; effort: high.',text)
        self.assertEqual({'state':'current','file_revision':1,'saved_revision':1,'path':'.console/TEAM.md'},
                         console_app.read('project','team')['instructions'])

    def test_drift_is_reported_and_update_action_repairs_it_preserving_authored_text(self):
        self.save()
        roles=copy.deepcopy(team.DEFAULT_ROLES); roles[0].update(agent='codex')
        # A team file left behind at revision 1 while the saved team moved on to 2.
        stale=self.team_file().read_text()
        self.save(roles,revision=1)
        self.team_file().write_text('Authored before\n'+stale+'Authored after\n')
        info=console_app.read('project','team')['instructions']
        self.assertEqual(('stale',1,2),(info['state'],info['file_revision'],info['saved_revision']))
        result=self.sync()
        self.assertEqual((True,'updated',2),(result['instruction_sync']['ok'],result['instruction_sync']['team'],result['revision']))
        self.assertEqual('current',result['instructions']['state'])
        text=self.team_file().read_text()
        self.assertIn('(revision 2)',text); self.assertIn('Authored before',text); self.assertIn('Authored after',text)
        self.assertEqual(1,text.count('<!-- caddie-team -->'))
        self.assertEqual('current',self.sync()['instruction_sync']['team'])

    def test_hand_edited_section_at_same_revision_and_missing_section_are_not_current(self):
        self.save()
        self.team_file().write_text(self.team_file().read_text().replace('Client: any','Client: codex',1))
        info=team.instructions_status()
        self.assertEqual(('stale',1,1),(info['state'],info['file_revision'],info['saved_revision']))
        self.team_file().write_text('Only authored guidance\n')
        self.assertEqual(('missing',None),(team.instructions_status()['state'],team.instructions_status()['file_revision']))
        self.sync()
        self.assertEqual('current',team.instructions_status()['state'])
        self.assertTrue(self.team_file().read_text().startswith('Only authored guidance'))

    def test_sync_failure_is_reported_by_save_and_update_without_losing_the_save(self):
        with patch('project_references.sync_team',side_effect=OSError('disk full')):
            result=self.save()
            self.assertEqual(1,result['revision'])
            self.assertEqual({'ok':False,'error':'TEAM.md was not updated: disk full'},result['instruction_sync'])
            self.assertEqual(1,team.state()['revision'])
            self.assertNotEqual('current',result['instructions']['state'])
            failed=self.sync()
            self.assertFalse(failed['instruction_sync']['ok']); self.assertIn('disk full',failed['instruction_sync']['error'])
        self.assertEqual('current',self.sync()['instructions']['state'])

    def test_reversed_duplicated_and_unpaired_markers_are_repaired_to_one_block(self):
        self.save()
        block=self.team_file().read_text().strip()
        body=block[len(project_references.TEAM_START):-len(project_references.TEAM_END)]
        broken={
            'reversed':'Authored before\n'+project_references.TEAM_END+body+project_references.TEAM_START+'\nAuthored after\n',
            'duplicated':'Authored before\n'+block+'\n'+block+'\n'+block+'\nAuthored after\n',
            'unpaired start':'Authored before\n'+project_references.TEAM_START+'\nAuthored after\n',
            'stray end':'Authored before\n'+block+'\n'+project_references.TEAM_END+'\nAuthored after\n'}
        for name,content in broken.items():
            with self.subTest(name):
                self.team_file().write_text(content)
                self.assertEqual('missing',team.instructions_status()['state'])
                first=self.sync()
                self.assertEqual(('updated','current'),(first['instruction_sync']['team'],first['instructions']['state']))
                once=self.team_file().read_bytes(); text=once.decode()
                self.assertEqual((1,1),(text.count(project_references.TEAM_START),text.count(project_references.TEAM_END)))
                self.assertTrue(text.startswith('Authored before\n'+project_references.TEAM_START)); self.assertTrue(text.endswith('Authored after\n'))
                again=self.sync()
                self.assertEqual(('current','current'),(again['instruction_sync']['team'],again['instructions']['state']))
                self.assertEqual(once,self.team_file().read_bytes())

    def test_only_a_user_can_update_team_instructions(self):
        with self.assertRaisesRegex(ValueError,'requires a user action'): self.sync('agent')
        with self.assertRaisesRegex(ValueError,'identity mismatch'):
            console_app.mutate('project','team.sync_instructions',{'project_id':'other','checkout_id':'other'})

if __name__ == '__main__': unittest.main()
