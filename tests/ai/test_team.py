import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from caddie.projects import bootstrap
from caddie.clients import console_app
from caddie.ai import project_references
from caddie.ai import team
from caddie.work import workspace as w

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
        with patch('caddie.ai.agent.stream') as stream, patch('caddie.ai.agent.ask') as ask:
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

    def test_reading_the_team_repairs_drift_and_preserves_authored_text(self):
        self.save()
        roles=copy.deepcopy(team.DEFAULT_ROLES); roles[0].update(agent='codex')
        # A team file left behind at revision 1 while the saved team moved on to 2 (e.g. after a pull).
        stale=self.team_file().read_text()
        self.save(roles,revision=1)
        self.team_file().write_text('Authored before\n'+stale+'Authored after\n')
        info=team.instructions_status()  # the status check itself never writes
        self.assertEqual(('stale',1,2),(info['state'],info['file_revision'],info['saved_revision']))
        read=console_app.read('project','team')
        self.assertEqual(('current',True,'updated'),(read['instructions']['state'],read['instruction_sync']['ok'],read['instruction_sync']['team']))
        text=self.team_file().read_text()
        self.assertIn('(revision 2)',text); self.assertIn('Authored before',text); self.assertIn('Authored after',text)
        self.assertEqual(1,text.count('<!-- caddie-team -->'))
        again=console_app.read('project','team')
        self.assertEqual('current',again['instructions']['state']); self.assertNotIn('instruction_sync',again)
        self.assertEqual('current',self.sync()['instruction_sync']['team'])

    def test_reading_the_team_writes_a_missing_section_and_reports_a_failed_write(self):
        self.team_file().write_text('Only authored guidance\n')
        read=console_app.read('project','team')
        self.assertEqual('current',read['instructions']['state'])
        text=self.team_file().read_text()
        self.assertTrue(text.startswith('Only authored guidance\n')); self.assertEqual(1,text.count(project_references.TEAM_START))
        self.team_file().write_text('Only authored guidance\n')
        with patch('caddie.ai.project_references.sync_team',side_effect=OSError('read-only')):
            failed=console_app.read('project','team')
        self.assertEqual(('missing',False),(failed['instructions']['state'],failed['instruction_sync']['ok']))
        self.assertIn('read-only',failed['instruction_sync']['error'])
        self.assertEqual(0,failed['revision'])
        self.assertEqual('current',self.sync()['instructions']['state'])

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
        with patch('caddie.ai.project_references.sync_team',side_effect=OSError('disk full')):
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
                info=team.instructions_status()
                self.assertEqual(('error','malformed_markers'),(info['state'],info['reason']))
                # Reading the team never applies the repair rule: it would drop text between markers.
                read=console_app.read('project','team')
                self.assertEqual(('error',False),(read['instructions']['state'],'instruction_sync' in read))
                self.assertEqual(content,self.team_file().read_text())
                first=self.sync()
                self.assertEqual(('updated','current'),(first['instruction_sync']['team'],first['instructions']['state']))
                once=self.team_file().read_bytes(); text=once.decode()
                self.assertEqual((1,1),(text.count(project_references.TEAM_START),text.count(project_references.TEAM_END)))
                self.assertTrue(text.startswith('Authored before\n'+project_references.TEAM_START)); self.assertTrue(text.endswith('Authored after\n'))
                again=self.sync()
                self.assertEqual(('current','current'),(again['instruction_sync']['team'],again['instructions']['state']))
                self.assertEqual(once,self.team_file().read_bytes())

    def test_concurrent_reads_keep_authored_text_and_one_section(self):
        import threading
        for i in range(40):
            authored='Authored guidance '+str(i)+'\n'+'x'*4000+'\n'
            self.team_file().write_text(authored)
            errors=[]
            def read():
                try: console_app.read('project','team')
                except Exception as error: errors.append(error)
            threads=[threading.Thread(target=read) for _ in range(6)]
            for thread in threads: thread.start()
            for thread in threads: thread.join()
            text=self.team_file().read_text()
            self.assertEqual([],errors)
            self.assertTrue(text.startswith(authored),i)
            self.assertEqual((1,1),(text.count(project_references.TEAM_START),text.count(project_references.TEAM_END)))
        self.assertEqual([],list(self.team_file().parent.glob('.TEAM.md.*.tmp')))

    def test_only_a_user_can_update_team_instructions(self):
        with self.assertRaisesRegex(ValueError,'requires a user action'): self.sync('agent')
        with self.assertRaisesRegex(ValueError,'identity mismatch'):
            console_app.mutate('project','team.sync_instructions',{'project_id':'other','checkout_id':'other'})


class TeamSwitchesAndLimitCase(unittest.TestCase):
    """Roles can be switched off (core roles stay on) and one team-wide limit caps parallel sessions."""
    setUp, tearDown, save = TeamCase.setUp, TeamCase.tearDown, TeamCase.save
    def roles(self, **off):
        roles=copy.deepcopy(team.DEFAULT_ROLES)
        for role in roles:
            if role['id'] in off: role['enabled']=off[role['id']]
        return roles

    def test_defaults_and_legacy_records_read_as_enabled_with_limit_two(self):
        state=team.state()
        self.assertEqual(2,state['max_parallel']); self.assertTrue(all(r['enabled'] for r in state['roles']))
        legacy=[{k:v for k,v in r.items() if k!='enabled'} for r in copy.deepcopy(team.DEFAULT_ROLES)]
        with w.database() as conn: w.put(conn,'team','project',{'roles':legacy})
        state=team.state()
        self.assertEqual((1,2),(state['revision'],state['max_parallel'])); self.assertTrue(all(r['enabled'] for r in state['roles']))

    def test_juniors_and_katib_switch_off_keeping_their_settings(self):
        roles=self.roles(sanad_junior=False,raqeeb_junior=False,katib=False)
        roles[4].update(agent='claude',model='opus',effort='high')
        self.save(roles)
        saved={r['id']:r for r in team.state()['roles']}
        self.assertEqual([False,False,False],[saved[i]['enabled'] for i in ('sanad_junior','raqeeb_junior','katib')])
        self.assertEqual(('claude','opus','high'),(saved['sanad_junior']['agent'],saved['sanad_junior']['model'],saved['sanad_junior']['effort']))
        text=(self.root/project_references.TEAM).read_text()
        self.assertIn('- Sanad (sanad_junior): off. Do not delegate to this role.',text)
        self.assertIn('Katib is off: there is no separate documentation checkpoint. Sanad updates the affected documentation',text)
        self.save([{**r,'enabled':True} for r in team.state()['roles']],1)
        self.assertEqual(('claude','opus'),(team.state()['roles'][4]['agent'],team.state()['roles'][4]['model']))
        self.assertNotIn('off. Do not delegate',(self.root/project_references.TEAM).read_text())

    def test_core_roles_stay_on(self):
        for off,message in [({'qaid':False},'Qaid leads every task'),
                            ({'sanad_senior':False,'sanad_junior':False},'at least one Sanad'),
                            ({'raqeeb_senior':False,'raqeeb_junior':False},'at least one Raqeeb')]:
            with self.subTest(off=off),self.assertRaisesRegex(ValueError,message): self.save(self.roles(**off))
        for value in ('no',0,None):
            roles=self.roles(); roles[4]['enabled']=value
            with self.subTest(enabled=value),self.assertRaisesRegex(ValueError,'on/off'): self.save(roles)
        self.assertEqual(0,team.state()['revision'])
        self.save(self.roles(sanad_senior=False,raqeeb_junior=False))
        self.assertEqual(1,team.state()['revision'])

    def test_parallel_limit_is_validated_saved_and_revision_checked(self):
        for value in (0,11,1.5,'3',True,None):
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'Parallel limit'): self.save(max_parallel=value)
        self.assertEqual(0,team.state()['revision'])
        self.save(max_parallel=10)
        self.assertEqual(10,team.state()['max_parallel'])
        self.assertIn('at most 10 team sessions run at the same time',(self.root/project_references.TEAM).read_text())
        with self.assertRaisesRegex(ValueError,'Stale revision'): self.save(revision=0,max_parallel=1)
        self.save(revision=1,max_parallel=1)
        self.assertIn('at most 1 team session runs at the same time',(self.root/project_references.TEAM).read_text())

    def test_an_older_page_keeps_saved_switches_and_limit(self):
        self.save(self.roles(katib=False),max_parallel=4)
        old=[{k:v for k,v in r.items() if k!='enabled'} for r in copy.deepcopy(team.DEFAULT_ROLES)]
        old[0]['name']='Lead'
        self.save(old,1)
        state=team.state()
        self.assertEqual((4,False,'Lead'),(state['max_parallel'],state['roles'][3]['enabled'],state['roles'][0]['name']))

if __name__ == '__main__': unittest.main()
