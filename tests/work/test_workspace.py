from __future__ import annotations
import concurrent.futures
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from caddie.projects import bootstrap
from caddie.work import workspace as w


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        bootstrap.initialize(self.root)
        self.patches = [patch.object(w.project, 'ROOT', self.root), patch.object(w.project, 'DATA', self.root / '.console'),
                        patch.object(w.project, 'RUN_LOGS', self.root / '.console/var/runs'),
                        patch.object(w.tasks, 'read', return_value={'tasks': [{'id': 'T-1', 'title': 'Fixture'}]})]
        for p in self.patches: p.start()
        self.ident = {k:v for k,v in w.identity().items() if k in ('project_id','checkout_id')}
    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        self.tmp.cleanup()
    def call(self, action, **args):
        return w.mutate(action, {**self.ident, **args})
    def session(self):
        result = self.call('session.register', client='codex')
        return {'session_id':result['id'], 'session_token':result['session_token']}
    def test_claim_race_one_winner_and_explicit_release(self):
        sessions = [self.session(), self.session()]
        def claim(s):
            try: return self.call('claim.acquire', task_id='T-1', **s)
            except ValueError: return None
        with concurrent.futures.ThreadPoolExecutor(2) as pool: results = list(pool.map(claim, sessions))
        self.assertEqual(1, sum(r is not None for r in results))
        winner = next(i for i,r in enumerate(results) if r)
        self.call('claim.release', task_id='T-1', expected_revision=results[winner]['revision'], **sessions[winner])
        self.assertTrue(claim(sessions[1-winner]))
    def test_identity_idempotency_and_stale_revision(self):
        with self.assertRaisesRegex(ValueError,'identity mismatch'): w.mutate('session.register', {'client':'codex'})
        first = self.call('session.register',client='codex',idempotency_key='one')
        second = self.call('session.register',client='codex',idempotency_key='one')
        self.assertEqual(first['id'],second['id']); self.assertNotIn('session_token',second)
        with self.assertRaisesRegex(ValueError,'different request'): self.call('session.register',client='manual',idempotency_key='one')
        with self.assertRaisesRegex(ValueError,'Stale revision'): self.call('session.heartbeat',session_id=first['id'],session_token=first['session_token'],expected_revision=0)
    def test_snapshot_ignores_board_but_detects_code(self):
        source=self.root/'app.py'; source.write_text('x=1')
        first=w.snapshot(); (self.root/'.console/board/cards/card.json').write_text('{}')
        self.assertTrue(w.same_snapshot(first,w.snapshot()))
        source.write_text('x=2'); self.assertFalse(w.same_snapshot(first,w.snapshot()))
    def test_removed_conversation_and_review_actions_are_unknown(self):
        for action in ('question.ask','question.answer','check.template','check.propose','check.record',
                       'review.submit','handoff.add'):
            with self.subTest(action=action),self.assertRaisesRegex(ValueError,'Unknown workspace action'):
                self.call(action,task_id='T-1')

    def test_removed_records_and_browser_event_feed_are_unreadable(self):
        for section,args in (('templates',{}),('events',{}),('records',{'kind':'question'}),
                             ('records',{'kind':'check'}),('records',{'kind':'review'}),
                             ('records',{'kind':'handoff'})):
            with self.subTest(section=section,args=args),self.assertRaisesRegex(ValueError,'Unknown'):
                w.read(section,args)

    def test_dead_record_cleanup_removes_existing_rows_and_cached_requests_once(self):
        with w.database() as conn:
            conn.execute("DELETE FROM records WHERE kind='system' AND id='round-35-dead-workflow-cleanup'")
            for kind in ('question','check','review','handoff'): w.put(conn,kind,'old',{'task_id':'T-1'})
            conn.execute("INSERT INTO requests VALUES('old','digest','{}')")
        with w.database() as conn:
            self.assertFalse(any(w.rows(conn,kind) for kind in ('question','check','review','handoff')))
            self.assertEqual(0,conn.execute('SELECT count(*) FROM requests').fetchone()[0])

    def test_owned_run_stop_is_recorded_on_its_registered_session(self):
        session=self.call('session.register',client='codex',run_id='run-1')
        stopped=w.stop_owned_run('run-1')
        self.assertEqual(session['id'],stopped['id'])
        self.assertEqual(stopped['stop_requested_at'],stopped['stop_acknowledged_at'])

    def test_supervised_stop_request_can_be_acknowledged_by_its_session(self):
        session=self.call('session.register',client='codex',run_id='run-1')
        requested=self.call('stop.request',id=session['id'],expected_revision=1)
        acknowledged=self.call('stop.ack',session_id=session['id'],session_token=session['session_token'])
        self.assertEqual(requested['stop_requested_at'],acknowledged['stop_requested_at'])
        self.assertIsNotNone(acknowledged['stop_acknowledged_at'])

    def test_compact_briefing_defers_expensive_details(self):
        from caddie.ai import project_references, advisor, skill_hub
        project_references.ensure(self.root)
        with patch.object(advisor,'get_state',side_effect=AssertionError('Should load on demand')),patch.object(skill_hub,'read',side_effect=AssertionError('Should load on demand')):
            brief=w.read('briefing',{'task_id':'T-1','compact':True})
        self.assertEqual('T-1',brief['task']['id'])
        self.assertNotIn('team',brief)
        self.assertNotIn('records',brief)
        self.assertNotIn('architecture',brief)
        self.assertIn('references/backend.md',brief['reference'])

if __name__=='__main__': unittest.main()
