from __future__ import annotations
import concurrent.futures
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bootstrap
import workspace as w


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
    def test_agent_cannot_claim_human_acceptance(self):
        with self.assertRaisesRegex(ValueError,'explicit user'): w.mutate('review.submit',{**self.ident,'task_id':'T-1','decision':'accept','summary':'ok'},actor='codex')
    def test_manual_check_staleness_blocks_acceptance(self):
        (self.root/'app.py').write_text('x=1')
        check=self.call('check.propose',task_id='T-1',criterion='works')
        self.call('check.record',id=check['id'],expected_revision=1,verdict='passed',observation='exercised form')
        self.call('review.submit',task_id='T-1',decision='accept',summary='accepted')
        (self.root/'app.py').write_text('x=2')
        with self.assertRaisesRegex(ValueError,'current passing'): self.call('review.submit',task_id='T-1',decision='accept',summary='accepted')
    def test_handoff_releases_claim_and_redacts(self):
        session=self.session(); self.call('claim.acquire',task_id='T-1',**session)
        value=self.call('handoff.add',task_id='T-1',goal='Fix',next_action='Check password=secret',**session)
        self.assertNotIn('password=secret',value['next_action']); self.assertTrue(w.get_state()['claims'][0]['released'])
    def test_check_templates_are_plain_english_strings_and_ignore_legacy_locale(self):
        template=w.read('templates')['login']
        self.assertTrue(all(isinstance(value,str) for value in template['criteria']))
        result=self.call('check.template',task_id='T-1',template='login',locale='ar')
        self.assertEqual(template['criteria'],[item['criterion'] for item in result['checks']])

if __name__=='__main__': unittest.main()
