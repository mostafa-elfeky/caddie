"""Approvals: the queue's state rules, who may move an item, and what reaches the publish script."""
from __future__ import annotations

import json
import os
import re
import signal
import socket
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from unittest import mock

import caddie
from caddie import approvals, nav, runner
from caddie import WEB_DIR

PAGE = (WEB_DIR / 'approvals.html').read_text()

CONFIG = {"kinds": {"post": {
    "label": "Post", "languages": ["ar", "en"],
    "prepare": {"script": "post-prepare", "label": "Prepare", "input_label": "Focus"},
    "revise": {"script": "post-revise", "label": "Ask for a change"},
    "publish": {"script": "post-publish"},
    "env_file": "var/post.env",
    "channels": [
        {"id": "alpha", "label": "Alpha", "requires": ["ALPHA_TOKEN"]},
        {"id": "beta", "label": "Beta", "requires": ["BETA_TOKEN", "BETA_ID"]},
        {"id": "hand", "label": "By hand", "manual": True},
    ]}}}


def _png(path: Path) -> Path:
    """A real 1x1 PNG, so the asset checks see an image."""
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    raw = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(b'\x00\xff\x00\x00')) + chunk(b'IEND', b'')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return path


class FakeRun:
    _n = 0

    def __init__(self, script_id='post-publish'):
        FakeRun._n += 1
        self.id = 'run-%d' % FakeRun._n
        self.script_id = script_id
        self.done = True        # a fake run is never "live": the tests finish jobs themselves
        self.exit_code = 0
        self.stopped_by_user = False


class ApprovalsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.saved = (approvals.APPROVALS_DIR, approvals.VAR_DIR)
        approvals.APPROVALS_DIR = self.root / 'approvals'
        approvals.VAR_DIR = self.root / 'var' / 'approvals'
        approvals.APPROVALS_DIR.mkdir(parents=True)
        (approvals.APPROVALS_DIR / 'config.json').write_text(json.dumps(CONFIG))
        self.env_file = self.root / 'post.env'
        self.env_file.write_text('ALPHA_TOKEN=a-secret-value\nBETA_TOKEN=\n')  # alpha connected, beta not
        self.runs_dir = self.root / 'runs'
        self.patches = [
            mock.patch.dict(os.environ, {'CADDIE_APPROVALS_ENV_FILE': str(self.env_file)}),
            mock.patch.object(runner, 'RUNS_DIR', str(self.runs_dir)),  # run logs live here in tests
            mock.patch.object(approvals, '_start_run', side_effect=self._fake_run),
            mock.patch.object(approvals, '_watch', lambda job_id, run: None),  # the test finishes jobs itself
        ]
        for patch in self.patches:
            patch.start()
        self.runs = []          # (script id, env) of every run the engine started
        self.behaviour = None   # writes the script's answer, like the real script would

    def tearDown(self):
        for patch in reversed(self.patches):
            patch.stop()
        approvals.APPROVALS_DIR, approvals.VAR_DIR = self.saved
        self.temp.cleanup()

    def _fake_run(self, script_id, env):
        self.runs.append((script_id, dict(env)))
        if self.behaviour:
            self.behaviour(env)
        run = FakeRun(script_id)
        log = getattr(self, 'log_text', None)
        if log is not None:  # what the script printed, as the runner would have logged it
            (self.runs_dir / run.id).mkdir(parents=True, exist_ok=True)
            (self.runs_dir / run.id / 'output.log').write_text(log)
        with runner.RUNS_LOCK:  # a job whose run is not live in this worker is reconciled as orphaned
            runner.RUNS[run.id] = run
        self.addCleanup(runner.RUNS.pop, run.id, None)
        return run

    def _publish(self, results):
        """The publish script answering for the newest job, as the real run would."""
        job = [j for j in approvals._read_jobs() if j['action'] == 'publish' and j['status'] == 'running'][-1]
        (approvals.VAR_DIR / 'jobs' / job['id'] / 'answer.json').write_text(json.dumps({'results': results}))
        return approvals.finish_job(job['id'], 0)

    def _finish_last(self, exit_code=0):
        job = approvals._read_jobs()[-1]
        return approvals.finish_job(job['id'], exit_code)

    def _draft(self, by='agent'):
        return approvals.create('post', {'ar': '\u0646\u0635 \u0639\u0631\u0628\u064a', 'en': 'English text'}, title='Daily',
                                channels=['alpha', 'beta', 'hand'], created_by=by)

    # --- configuration --------------------------------------------------------

    def test_channel_state_reads_key_presence_and_never_the_values(self):
        state = {c['id']: c for c in approvals.channel_state(approvals.load_config()['post'])}
        self.assertTrue(state['alpha']['connected'])
        self.assertFalse(state['beta']['connected'])
        self.assertEqual(['BETA_TOKEN', 'BETA_ID'], state['beta']['missing'])
        self.assertTrue(state['hand']['manual'])
        self.assertFalse(state['hand']['connected'])
        self.assertNotIn('a-secret-value', json.dumps(approvals.state()))

    def test_a_kind_without_a_script_id_is_refused(self):
        bad = {"kinds": {"post": {"prepare": {"label": "no script"}}}}
        (approvals.APPROVALS_DIR / 'config.json').write_text(json.dumps(bad))
        with self.assertRaises(ValueError):
            approvals.load_config()

    def test_the_page_shows_the_revise_label_from_config(self):
        kind = approvals.kinds_view()[0]
        self.assertEqual('Ask for a change', kind['revise']['label'])
        self.assertEqual([{'code': 'ar', 'rtl': True}, {'code': 'en', 'rtl': False}], kind['languages'])

    # --- drafts ---------------------------------------------------------------

    def test_an_assistant_may_create_a_draft_but_not_edit_it(self):
        item = self._draft()
        self.assertEqual(('A-0001', 'DRAFT', 'agent'), (item['id'], item['status'], item['created_by']))
        with self.assertRaises(PermissionError):
            approvals.edit(item['id'], 'agent', title='sneaky')
        edited = approvals.edit(item['id'], 'user', variants={'en': 'Better'})
        self.assertEqual('Better', edited['variants']['en'])
        self.assertEqual('\u0646\u0635 \u0639\u0631\u0628\u064a', edited['variants']['ar'])

    def test_only_a_draft_can_be_edited_rejected_or_approved(self):
        item = self._draft()
        approvals.reject(item['id'], 'user')
        for move in (lambda: approvals.edit(item['id'], 'user', title='x'),
                     lambda: approvals.reject(item['id'], 'user'),
                     lambda: approvals.approve(item['id'], 'user')):
            with self.assertRaises(ValueError):
                move()
        self.assertEqual('REJECTED', approvals.get(item['id'])['status'])
        self.assertEqual([], self.runs)

    def test_assets_are_copied_in_and_a_file_outside_the_root_is_refused(self):
        source = _png(self.root / 'in' / 'card.png')
        item = approvals.create('post', {'ar': 'a', 'en': 'b'}, assets=[{'file': 'card.png', 'label': 'Card'}],
                                asset_root=self.root / 'in')
        self.assertEqual('assets/A-0001/card.png', item['assets'][0]['file'])
        self.assertTrue((approvals.APPROVALS_DIR / 'assets' / 'A-0001' / 'card.png').is_file())
        outside = _png(self.root / 'elsewhere.png')
        with self.assertRaises(ValueError):
            approvals.create('post', {'ar': 'a', 'en': 'b'}, assets=[str(outside)], asset_root=source.parent)

    # --- approve --------------------------------------------------------------

    def test_an_assistant_cannot_approve(self):
        item = self._draft()
        with self.assertRaises(PermissionError):
            approvals.approve(item['id'], 'agent')
        self.assertEqual('DRAFT', approvals.get(item['id'])['status'])
        self.assertEqual([], self.runs)

    def test_approve_publishes_only_connected_channels(self):
        item = approvals.approve(self._draft()['id'], 'user')
        self.assertEqual('APPROVED', item['status'])
        self.assertEqual('pending', item['deliveries']['alpha']['status'])
        self.assertEqual(('skipped', 'not connected'), (item['deliveries']['beta']['status'],
                                                        item['deliveries']['beta']['error']))
        self.assertEqual('manual', item['deliveries']['hand']['status'])
        self.assertEqual(1, len(self.runs))
        script, env = self.runs[0]
        self.assertEqual('post-publish', script)
        self.assertEqual('alpha', env['CADDIE_APPROVAL_CHANNELS'])
        self.assertEqual(str(self.env_file), env['CADDIE_APPROVAL_ENV_FILE'])
        snapshot = json.loads(Path(env['CADDIE_APPROVAL_ITEM']).read_text())
        self.assertEqual('APPROVED', snapshot['status'])

    def test_approve_with_nothing_connected_starts_no_run(self):
        item = approvals.approve(self._draft()['id'], 'user', channels=['beta', 'hand'])
        self.assertEqual('APPROVED', item['status'])
        self.assertEqual([], self.runs)

    def test_approve_needs_a_channel(self):
        item = self._draft()
        with self.assertRaises(ValueError):
            approvals.approve(item['id'], 'user', channels=[])
        self.assertEqual('DRAFT', approvals.get(item['id'])['status'])

    def test_a_publish_that_cannot_start_leaves_a_failed_channel_not_a_pending_one(self):
        item = self._draft()
        with mock.patch.object(approvals, '_start_run', side_effect=RuntimeError('script is busy')):
            after = approvals.approve(item['id'], 'user')
        self.assertEqual('FAILED', after['status'])
        self.assertEqual(('failed', 'script is busy'), (after['deliveries']['alpha']['status'],
                                                         after['deliveries']['alpha']['error']))

    # --- publish results -------------------------------------------------------

    def test_final_status_follows_the_channel_results(self):
        cases = [({'alpha': {'status': 'dry_run', 'detail': 'nothing sent'}}, 'APPROVED'),
                 ({'alpha': {'status': 'published', 'link': 'https://x/1'}}, 'PUBLISHED'),
                 ({'alpha': {'status': 'failed', 'error': 'HTTP 400'}}, 'FAILED'),
                 ({}, 'FAILED')]  # a channel the script did not answer for counts as failed
        for results, expected in cases:
            item = approvals.approve(self._draft()['id'], 'user')
            self._publish(results)
            self.assertEqual(expected, approvals.get(item['id'])['status'], results)

    def test_results_for_a_draft_are_refused(self):
        item = self._draft()
        with self.assertRaises(ValueError):
            approvals.apply_publish_results(item['id'], {'alpha': {'status': 'published'}}, ['alpha'])

    def test_results_touch_only_the_channels_the_run_was_given(self):
        item = approvals.approve(self._draft()['id'], 'user')
        approvals.apply_publish_results(item['id'], {'alpha': {'status': 'published'},
                                                     'beta': {'status': 'published'}}, ['alpha'])
        after = approvals.get(item['id'])
        self.assertEqual('published', after['deliveries']['alpha']['status'])
        self.assertEqual('skipped', after['deliveries']['beta']['status'])

    # --- retry ----------------------------------------------------------------

    def test_retry_sends_one_channel_and_leaves_the_others(self):
        item = approvals.approve(self._draft()['id'], 'user')
        self._publish({'alpha': {'status': 'failed', 'error': 'timeout'}})
        self.env_file.write_text('ALPHA_TOKEN=a\nBETA_TOKEN=b\nBETA_ID=c\n')  # beta connected later
        approvals.retry_channel(item['id'], 'user', 'beta')
        self.assertEqual('beta', self.runs[-1][1]['CADDIE_APPROVAL_CHANNELS'])
        after = approvals.get(item['id'])
        self.assertEqual('failed', after['deliveries']['alpha']['status'])
        self.assertEqual('pending', after['deliveries']['beta']['status'])
        with self.assertRaises(ValueError):  # one publish at a time per item
            approvals.retry_channel(item['id'], 'user', 'alpha')

    def test_retry_is_refused_where_it_makes_no_sense(self):
        draft = self._draft()
        with self.assertRaises(ValueError):
            approvals.retry_channel(draft['id'], 'user', 'alpha')          # not approved yet
        item = approvals.approve(draft['id'], 'user')
        self._publish({'alpha': {'status': 'published'}})
        self.assertEqual('PUBLISHED', approvals.get(item['id'])['status'])
        for channel, why in (('alpha', 'already published'), ('hand', 'by hand'), ('beta', 'not connected')):
            with self.assertRaisesRegex(ValueError, why):
                approvals.retry_channel(item['id'], 'user', channel)
        with self.assertRaises(PermissionError):
            approvals.retry_channel(item['id'], 'agent', 'beta')

    # --- prepare / revise --------------------------------------------------------

    def test_a_failed_prepare_leaves_no_item(self):
        self.behaviour = lambda env: Path(env['CADDIE_APPROVAL_OUT']).write_text('{"variants": {"ar": "half"')
        approvals.prepare('post', 'user', 'phones')
        job = self._finish_last(exit_code=1)
        self.assertEqual('failed', job['status'])
        self.assertIn('exited 1', job['error'])
        self.assertEqual([], approvals.state()['items'])
        self.assertFalse((approvals.VAR_DIR / 'jobs' / job['id']).exists())

    def test_an_invalid_answer_also_leaves_no_item(self):
        self.behaviour = lambda env: Path(env['CADDIE_APPROVAL_OUT']).write_text(json.dumps({'variants': {'ar': 'x'}}))
        approvals.prepare('post', 'user')
        job = self._finish_last()
        self.assertEqual('failed', job['status'])
        self.assertEqual([], approvals.state()['items'])

    def test_a_good_prepare_creates_an_assistant_draft_with_its_images(self):
        def answer(env):
            self.assertEqual('prepare', env['CADDIE_APPROVAL_ACTION'])
            self.assertEqual('phones', env['CADDIE_APPROVAL_INPUT'])
            _png(Path(env['CADDIE_APPROVAL_ASSETS']) / 'card-square.png')
            Path(env['CADDIE_APPROVAL_OUT']).write_text(json.dumps({
                'title': 'Phones', 'variants': {'ar': '\u0639\u0631\u0628\u064a', 'en': 'English'}, 'notes': 'n',
                'assets': [{'file': 'card-square.png', 'label': 'Square', 'width': 1080, 'height': 1080}],
                'meta': {'items': [1, 2]}}))
        self.behaviour = answer
        with self.assertRaises(PermissionError):
            approvals.prepare('post', 'agent')
        approvals.prepare('post', 'user', 'phones')
        with self.assertRaises(ValueError):  # one prepare at a time
            approvals.prepare('post', 'user')
        job = self._finish_last()
        self.assertEqual(('done', 'A-0001'), (job['status'], job['item_id']))
        item = approvals.get('A-0001')
        self.assertEqual(('DRAFT', 'assistant', 'Phones'), (item['status'], item['created_by'], item['title']))
        self.assertEqual(1080, item['assets'][0]['width'])
        self.assertTrue(approvals.asset_path('A-0001', 'card-square.png').is_file())
        self.assertIn('focus: phones', json.dumps(item['history']))

    def test_revise_replaces_the_draft_and_only_a_draft(self):
        item = self._draft()

        def answer(env):
            self.assertEqual('make it shorter', env['CADDIE_APPROVAL_INPUT'])
            current = json.loads(Path(env['CADDIE_APPROVAL_ITEM']).read_text())
            self.assertEqual('English text', current['variants']['en'])
            Path(env['CADDIE_APPROVAL_OUT']).write_text(json.dumps({'variants': {'ar': '\u0623\u0642\u0635\u0631', 'en': 'Shorter'}}))
        self.behaviour = answer
        with self.assertRaises(PermissionError):
            approvals.revise(item['id'], 'agent', 'x')
        approvals.revise(item['id'], 'user', 'make it shorter')
        job = self._finish_last()
        self.assertEqual('done', job['status'])
        self.assertEqual({'ar': '\u0623\u0642\u0635\u0631', 'en': 'Shorter'}, approvals.get(item['id'])['variants'])
        approvals.reject(item['id'], 'user')
        with self.assertRaises(ValueError):
            approvals.revise(item['id'], 'user', 'again')

    def test_approve_waits_for_a_revision_and_a_late_revision_is_dropped(self):
        item = self._draft()
        self.behaviour = lambda env: Path(env['CADDIE_APPROVAL_OUT']).write_text(
            json.dumps({'variants': {'ar': 'late', 'en': 'late'}}))
        approvals.revise(item['id'], 'user', 'x')
        with self.assertRaisesRegex(ValueError, 'right now'):  # approving text that is being rewritten
            approvals.approve(item['id'], 'user', channels=['hand'])
        approvals.reject(item['id'], 'user')
        self.assertEqual(1, len(self.runs))
        job = self._finish_last()
        self.assertEqual('failed', job['status'])
        self.assertEqual('English text', approvals.get(item['id'])['variants']['en'])

    # --- round 2: verify before publish, reasons, guards -------------------------

    def _with_config(self, **extra):
        config = json.loads(json.dumps(CONFIG))
        config['kinds']['post'].update(extra)
        (approvals.APPROVALS_DIR / 'config.json').write_text(json.dumps(config))

    def _verify_answer(self, ok=True):
        job = approvals._read_jobs()[-1]
        self.assertEqual('verify', job['action'])
        (approvals.VAR_DIR / 'jobs' / job['id'] / 'answer.json').write_text(
            json.dumps({'ok': ok, 'checked_at': '2026-10-23T05:00:00Z'}))
        return approvals.finish_job(job['id'], 0)

    def test_approve_runs_the_verify_script_first_and_publishes_only_after_it_passes(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        item = self._draft()
        after = approvals.approve(item['id'], 'user', channels=['alpha', 'hand'])
        self.assertEqual('DRAFT', after['status'])                       # nothing moved yet
        self.assertEqual(['post-verify'], [r[0] for r in self.runs])
        env = self.runs[0][1]
        self.assertEqual(('verify', 'alpha,hand'), (env['CADDIE_APPROVAL_ACTION'], env['CADDIE_APPROVAL_CHANNELS']))
        with self.assertRaisesRegex(ValueError, 'being checked'):        # no second click while checking
            approvals.approve(item['id'], 'user')
        job = self._verify_answer()
        self.assertEqual('done', job['status'])
        after = approvals.get(item['id'])
        self.assertEqual(('APPROVED', '2026-10-23T05:00:00Z'), (after['status'], after['checked_at']))
        self.assertEqual(['alpha', 'hand'], after['channels'])
        self.assertEqual(['post-verify', 'post-publish'], [r[0] for r in self.runs])
        self.assertEqual('alpha', self.runs[-1][1]['CADDIE_APPROVAL_CHANNELS'])

    def test_a_failed_check_blocks_the_publish_and_says_why(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        item = self._draft()
        self.log_text = ('$ python3 verify.py\nChecking 3 quoted prices ...\n'
                         'FAILED: the draft quotes prices that are not current:\n'
                         '  - item 1 (Kettle): draft says 900, the API says 950 now\n'
                         '  - item 2 (Fan): price is stale\n')
        approvals.approve(item['id'], 'user')
        job = self._finish_last(exit_code=1)
        self.assertEqual('failed', job['status'])
        self.assertTrue(job['error'].startswith('the draft quotes prices that are not current:'))
        self.assertIn('item 1 (Kettle): draft says 900, the API says 950 now', job['error'])
        self.assertIn('item 2 (Fan): price is stale', job['error'])
        after = approvals.get(item['id'])
        self.assertEqual('DRAFT', after['status'])
        self.assertEqual('check failed', after['history'][-1]['event'])
        self.assertIn('950', after['history'][-1]['detail'])
        self.assertEqual(['post-verify'], [r[0] for r in self.runs])    # no publish run
        # The log outlives the job: its folder is gone, the run log is still readable.
        self.assertFalse((approvals.VAR_DIR / 'jobs' / job['id']).exists())
        self.assertIn('the API says 950 now', approvals.job_log(job['id']))

    def test_an_edit_during_the_check_stops_the_approve(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        item = self._draft()
        approvals.approve(item['id'], 'user')
        approvals.edit(item['id'], 'user', variants={'en': 'Now 800'})
        job = self._verify_answer()
        self.assertEqual('failed', job['status'])
        self.assertIn('changed while it was being checked', job['error'])
        self.assertEqual('DRAFT', approvals.get(item['id'])['status'])
        self.assertEqual(['post-verify'], [r[0] for r in self.runs])

    def test_retry_is_checked_again_too(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        item = self._draft()
        approvals.approve(item['id'], 'user')
        self._verify_answer()
        self._publish({'alpha': {'status': 'failed', 'error': 'timeout'}})
        approvals.retry_channel(item['id'], 'user', 'alpha')
        self.assertEqual('post-verify', self.runs[-1][0])
        self.assertEqual('alpha', self.runs[-1][1]['CADDIE_APPROVAL_CHANNELS'])
        self.assertEqual('failed', approvals.get(item['id'])['deliveries']['alpha']['status'])  # not yet pending
        self._verify_answer()
        self.assertEqual('post-publish', self.runs[-1][0])
        self.assertEqual('pending', approvals.get(item['id'])['deliveries']['alpha']['status'])

    def test_retry_only_targets_channels_selected_at_approve(self):
        item = approvals.approve(self._draft()['id'], 'user', channels=['alpha', 'hand'])
        self._publish({'alpha': {'status': 'failed', 'error': 'timeout'}})
        self.env_file.write_text('ALPHA_TOKEN=a\nBETA_TOKEN=b\nBETA_ID=c\n')  # beta connected later
        with self.assertRaisesRegex(ValueError, 'not selected'):
            approvals.retry_channel(item['id'], 'user', 'beta')
        self.assertEqual(['alpha', 'hand'], approvals.get(item['id'])['channels'])

    def test_an_item_without_an_image_cannot_be_approved_when_the_kind_requires_one(self):
        self._with_config(require_assets=True)
        item = self._draft()
        with self.assertRaisesRegex(ValueError, 'no image'):
            approvals.approve(item['id'], 'user')
        self.assertEqual(('DRAFT', []), (approvals.get(item['id'])['status'], self.runs))
        self.assertTrue(approvals.kinds_view()[0]['require_assets'])

    def test_dry_run_comes_from_the_kinds_switch_in_the_env_file(self):
        self._with_config(dry_run_key='POST_DRY_RUN')
        self.assertFalse(approvals.kinds_view()[0]['dry_run'])
        self.env_file.write_text('ALPHA_TOKEN=a-secret-value\nPOST_DRY_RUN=1\n')
        self.assertTrue(approvals.kinds_view()[0]['dry_run'])
        self.env_file.write_text('ALPHA_TOKEN=a-secret-value\nexport POST_DRY_RUN="false"\n')
        self.assertFalse(approvals.kinds_view()[0]['dry_run'])
        self.assertNotIn('a-secret-value', json.dumps(approvals.state()))
        bad = json.loads(json.dumps(CONFIG)); bad['kinds']['post']['dry_run_key'] = 'not a key'
        (approvals.APPROVALS_DIR / 'config.json').write_text(json.dumps(bad))
        with self.assertRaises(ValueError):
            approvals.load_config()

    def test_a_failed_prepare_carries_the_scripts_own_reason(self):
        self.log_text = ('$ python3 prepare.py\nAsking Claude (sonnet) ...\n'
                         'FAILED: Claude failed (exit 1): out of extra usage\n')
        approvals.prepare('post', 'user')
        job = self._finish_last(exit_code=1)
        self.assertEqual(('failed', 'Claude failed (exit 1): out of extra usage'), (job['status'], job['error']))
        self.assertIn('Asking Claude', approvals.job_log(job['id']))

    def test_without_a_failed_line_the_reason_is_the_last_thing_the_script_said(self):
        self.log_text = '$ python3 prepare.py\nTraceback (most recent call last):\nKeyError: \'items\'\n\n'
        approvals.prepare('post', 'user')
        self.assertEqual("KeyError: 'items'", self._finish_last(exit_code=1)['error'])

    def test_a_job_log_is_refused_for_unknown_jobs_and_odd_run_ids(self):
        with self.assertRaises(ValueError):
            approvals.job_log('J-nope')
        self.assertIsNone(approvals.reason_from_log('../../etc'))
        self.assertIsNone(approvals.reason_from_log(None))

    def test_checked_at_from_a_prepare_lands_on_the_draft_and_junk_is_ignored(self):
        for stamp, expected in (('2026-10-23T04:00:00Z', '2026-10-23T04:00:00Z'), ('yesterday', None)):
            self.behaviour = lambda env, stamp=stamp: Path(env['CADDIE_APPROVAL_OUT']).write_text(json.dumps({
                'variants': {'ar': '\u0639', 'en': 'e'}, 'checked_at': stamp}))
            approvals.prepare('post', 'user')
            job = self._finish_last()
            self.assertEqual(expected, approvals.get(job['item_id'])['checked_at'])


    # --- round 3: a page poll never kills a job that is starting or running ------------

    def _poll_while(self, action):
        """Run `action` while another thread polls jobs() as fast as it can, like the page does."""
        stop = threading.Event()
        errors = []

        def poll():
            while not stop.is_set():
                try:
                    approvals.jobs()
                except Exception as exc:  # pragma: no cover - the failure being tested for
                    errors.append(exc)
        pollers = [threading.Thread(target=poll) for _ in range(3)]
        for thread in pollers:
            thread.start()
        try:
            return action()
        finally:
            stop.set()
            for thread in pollers:
                thread.join()
            self.assertEqual([], errors)

    def _slow_run(self, script_id, env):
        time.sleep(0.003)            # the window between the job's first save and its run existing
        return self._fake_run(script_id, env)

    def test_polling_jobs_while_a_verify_or_publish_starts_never_reconciles_it_away(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        approvals._start_run.side_effect = self._slow_run
        for _ in range(60):
            item = self._draft()
            self._poll_while(lambda: approvals.approve(item['id'], 'user', channels=['alpha']))
            verify = approvals._read_jobs()[-1]
            self.assertEqual(('verify', 'running', None), (verify['action'], verify['status'], verify['error']))
            self.assertTrue((approvals.VAR_DIR / 'jobs' / verify['id'] / 'item.json').exists())
            self.assertIsNotNone(verify['run_id'])
            self._poll_while(self._verify_answer)       # its effect starts the publish while polling
            publish = [j for j in approvals._read_jobs() if j['action'] == 'publish'][-1]
            self.assertEqual(('publish', 'running', None), (publish['action'], publish['status'], publish['error']))
            self.assertTrue((approvals.VAR_DIR / 'jobs' / publish['id'] / 'item.json').exists())
            self._publish({'alpha': {'status': 'dry_run'}})
            self.assertEqual('dry_run', approvals.get(item['id'])['deliveries']['alpha']['status'])
        self.assertFalse(any('restarted' in (j.get('error') or '') for j in approvals._read_jobs()))

    def test_a_publish_is_reconciled_only_when_its_worker_and_its_script_are_both_gone(self):
        item = approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        job = approvals._read_jobs()[-1]
        dead = subprocess.Popen(['true']); dead.wait()
        approvals._LIVE.discard(job['id'])               # as seen from a worker that did not start it
        approvals._update_job(job['id'], owner_pid=dead.pid, run_id='gone', run_pid=os.getpid())
        self.assertEqual('running', approvals.jobs()[0]['status'])          # the script still runs
        runner.RUNS['gone'] = FakeRun(); runner.RUNS['gone'].done = False
        self.addCleanup(runner.RUNS.pop, 'gone', None)
        approvals._update_job(job['id'], run_pid=dead.pid)
        self.assertEqual('running', approvals.jobs()[0]['status'])          # its run is live here
        runner.RUNS.pop('gone')
        self.assertEqual('APPROVED', approvals.get(item['id'])['status'])
        job = approvals.jobs()[0]                                           # now nothing can finish it
        self.assertEqual(('failed', 'Caddie restarted while this was running'), (job['status'], job['error']))

    def test_two_finishers_apply_a_result_once(self):
        approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        job = approvals._read_jobs()[-1]
        approvals._FINISHING.add(job['id'])              # the watcher is finishing it right now
        self.assertEqual('running', approvals.finish_job(job['id'], None, error='second')['status'])
        approvals._FINISHING.discard(job['id'])


    # --- round 4: unknown after a crash, a queue per script, one check per click burst ----

    def _both_connected(self):
        self.env_file.write_text('ALPHA_TOKEN=a\nBETA_TOKEN=b\nBETA_ID=c\n')

    def _publish_job(self, item_id):
        return [j for j in approvals._read_jobs() if j['action'] == 'publish' and j['item_id'] == item_id][-1]

    def test_a_publish_that_dies_keeps_what_it_reported_and_marks_the_rest_may_be_posted(self):
        self._both_connected()
        item = approvals.approve(self._draft()['id'], 'user', channels=['alpha', 'beta'])
        job = self._publish_job(item['id'])
        # alpha was reported before the worker died (publish scripts write after every channel); beta was not.
        (approvals.VAR_DIR / 'jobs' / job['id'] / 'answer.json').write_text(json.dumps(
            {'results': {'alpha': {'status': 'published', 'link': 'https://example.test/p/1'}}}))
        done = approvals.finish_job(job['id'], None, error='Caddie restarted while this was running')
        after = approvals.get(item['id'])
        self.assertEqual('published', after['deliveries']['alpha']['status'])
        self.assertEqual(('unknown', approvals.UNKNOWN_ERROR),
                         (after['deliveries']['beta']['status'], after['deliveries']['beta']['error']))
        self.assertIn('restarted', after['deliveries']['beta']['detail'])
        self.assertEqual(('FAILED', 'failed'), (after['status'], done['status']))
        approvals.retry_channel(item['id'], 'user', 'beta')          # retry stays possible, the page warns first
        self.assertEqual('pending', approvals.get(item['id'])['deliveries']['beta']['status'])

    def test_a_publish_that_never_started_or_ended_cleanly_is_failed_not_unknown(self):
        self._both_connected()
        with mock.patch.object(approvals, '_start_run', side_effect=ValueError('post-publish cannot run here')):
            item = approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        self.assertEqual('failed', item['deliveries']['alpha']['status'])
        item = approvals.approve(self._draft()['id'], 'user', channels=['alpha', 'beta'])
        self._publish({'alpha': {'status': 'published'}})               # exit 0, beta left out
        self.assertEqual('failed', approvals.get(item['id'])['deliveries']['beta']['status'])
        item = approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        job = self._publish_job(item['id'])
        approvals.finish_job(job['id'], 1)                               # ran and crashed: may be posted
        self.assertEqual('unknown', approvals.get(item['id'])['deliveries']['alpha']['status'])

    def test_a_second_items_publish_waits_for_the_first_and_then_runs(self):
        first = approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        second = approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        self.assertEqual(['post-publish'], [r[0] for r in self.runs])   # one run at a time
        waiting = self._publish_job(second['id'])
        self.assertEqual(('queued', None, None), (waiting['status'], waiting['run_id'], waiting['error']))
        self.assertEqual('pending', approvals.get(second['id'])['deliveries']['alpha']['status'])
        self.assertFalse(any(j['status'] == 'failed' for j in approvals.jobs()))   # a poll leaves it queued
        with self.assertRaisesRegex(ValueError, 'publishing or being checked'):
            approvals.retry_channel(second['id'], 'user', 'alpha')
        job = self._publish_job(first['id'])
        (approvals.VAR_DIR / 'jobs' / job['id'] / 'answer.json').write_text(
            json.dumps({'results': {'alpha': {'status': 'published'}}}))
        approvals.finish_job(job['id'], 0)                               # the first ends: the second starts
        self.assertEqual(2, len(self.runs))
        started = self._publish_job(second['id'])
        self.assertEqual('running', started['status'])
        self.assertEqual(second['id'], self.runs[-1][1]['CADDIE_APPROVAL_ID'])
        self.assertTrue(Path(self.runs[-1][1]['CADDIE_APPROVAL_ITEM']).exists())   # snapshot taken at start
        self._publish({'alpha': {'status': 'published'}})
        self.assertEqual('PUBLISHED', approvals.get(second['id'])['status'])

    def test_a_second_check_is_queued_too(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        first, second = self._draft(), self._draft()
        approvals.approve(first['id'], 'user')
        approvals.approve(second['id'], 'user')
        jobs = [j for j in approvals._read_jobs() if j['action'] == 'verify']
        self.assertEqual(['running', 'queued'], [j['status'] for j in jobs])
        self.assertEqual(['post-verify'], [r[0] for r in self.runs])
        (approvals.VAR_DIR / 'jobs' / jobs[0]['id'] / 'answer.json').write_text(
            json.dumps({'ok': True, 'checked_at': '2026-10-23T05:00:00Z'}))
        approvals.finish_job(jobs[0]['id'], 0)
        self.assertEqual(['post-verify', 'post-publish', 'post-verify'], [r[0] for r in self.runs])
        self.assertEqual(second['id'], self.runs[-1][1]['CADDIE_APPROVAL_ID'])

    def test_simultaneous_approves_start_exactly_one_check(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        approvals._start_run.side_effect = self._slow_run
        for _ in range(10):
            item = self._draft()
            gate = threading.Barrier(8)
            outcomes = []

            def click():
                gate.wait()
                try:
                    approvals.approve(item['id'], 'user')
                    outcomes.append('started')
                except ValueError as exc:
                    outcomes.append(str(exc))
            threads = [threading.Thread(target=click) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(1, outcomes.count('started'), outcomes)
            self.assertTrue(all('being checked' in o for o in outcomes if o != 'started'), outcomes)
            checks = [j for j in approvals._read_jobs() if j['item_id'] == item['id'] and j['action'] == 'verify']
            self.assertEqual(['running'], [j['status'] for j in checks])
            self._verify_answer()
            self.assertEqual('APPROVED', approvals.get(item['id'])['status'])
            self._publish({'alpha': {'status': 'published'}})

    def test_a_queued_job_left_by_a_dead_worker_is_failed_as_never_run(self):
        approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        second = approvals.approve(self._draft()['id'], 'user', channels=['alpha'])
        job = self._publish_job(second['id'])
        dead = subprocess.Popen(['true']); dead.wait()
        approvals._LIVE.discard(job['id'])
        approvals._update_job(job['id'], owner_pid=dead.pid)
        failed = next(j for j in approvals.jobs() if j['id'] == job['id'])
        self.assertEqual(('failed', 'Caddie restarted before this started; nothing was run'),
                         (failed['status'], failed['error']))
        self.assertEqual('failed', approvals.get(second['id'])['deliveries']['alpha']['status'])  # nothing ran


    # --- copy text for hand-posted channels, banners for deleted items ------------

    def _prepare_answering(self, extra):
        def answer(env):
            Path(env['CADDIE_APPROVAL_OUT']).write_text(json.dumps({
                'title': 'T', 'variants': {'ar': '\u0639\u0631\u0628\u064a', 'en': 'English'}, **extra}))
        self.behaviour = answer
        approvals.prepare('post', 'user')
        return self._finish_last()

    def test_a_prepare_can_give_a_channel_its_own_copy_text(self):
        job = self._prepare_answering({'copy_text': {'hand': 'English\n\nlinks:\nhttps://example.test/1'}})
        self.assertEqual('done', job['status'])
        item = approvals.get(job['item_id'])
        self.assertEqual({'hand': 'English\n\nlinks:\nhttps://example.test/1'}, item['copy_text'])
        self.assertEqual({}, approvals.get(self._draft()['id'])['copy_text'])   # optional: none is {}

    def test_copy_text_is_validated_like_the_other_text(self):
        for bad in ({'nowhere': 'x'}, {'hand': 5}, {'hand': 'x' * (approvals.MAX_COPY_TEXT + 1)}, ['hand']):
            job = self._prepare_answering({'copy_text': bad})
            self.assertEqual('failed', job['status'], bad)
            self.assertIn('copy', job['error'])
        self.assertEqual([], approvals.state()['items'])   # a bad answer leaves no item

    def test_an_edit_that_changes_the_text_drops_the_stale_copy_text(self):
        item = self._prepare_answering({'copy_text': {'hand': 'English + links'}})
        item_id = item['item_id']
        # The page saves every field: the same text again, a new title or channels keep it.
        approvals.edit(item_id, 'user', title='New title', channels=['hand'],
                       variants={'ar': '\u0639\u0631\u0628\u064a', 'en': 'English'})
        self.assertEqual({'hand': 'English + links'}, approvals.get(item_id)['copy_text'])
        approvals.edit(item_id, 'user', variants={'en': 'English, edited'})
        self.assertEqual({}, approvals.get(item_id)['copy_text'])   # the page falls back to the variants

    def test_a_revision_replaces_the_copy_text_or_drops_it(self):
        item_id = self._prepare_answering({'copy_text': {'hand': 'old'}})['item_id']
        self.behaviour = lambda env: Path(env['CADDIE_APPROVAL_OUT']).write_text(json.dumps(
            {'variants': {'ar': 'a', 'en': 'b'}, 'copy_text': {'hand': 'b + links'}}))
        approvals.revise(item_id, 'user', 'x')
        self._finish_last()
        self.assertEqual({'hand': 'b + links'}, approvals.get(item_id)['copy_text'])
        self.behaviour = lambda env: Path(env['CADDIE_APPROVAL_OUT']).write_text(json.dumps(
            {'variants': {'ar': 'c', 'en': 'd'}}))
        approvals.revise(item_id, 'user', 'y')
        self._finish_last()
        self.assertEqual({}, approvals.get(item_id)['copy_text'])

    def test_a_finished_job_for_a_deleted_item_shows_no_banner(self):
        self._with_config(verify={'script': 'post-verify', 'label': 'prices'})
        gone, kept = self._draft(), self._draft()
        for item in (gone, kept):
            approvals.approve(item['id'], 'user')
            self._verify_answer(ok=False)
        failed = {j['item_id'] for j in approvals.state()['jobs'] if j['status'] == 'failed'}
        self.assertEqual({gone['id'], kept['id']}, failed)
        approvals._path(gone['id']).unlink()   # the item file was deleted by hand
        jobs = approvals.state()['jobs']
        self.assertEqual([kept['id']], [j['item_id'] for j in jobs])
        # A job still in flight is shown even so: it may yet publish something.
        approvals.revise(kept['id'], 'user', 'x')
        approvals._path(kept['id']).unlink()
        self.assertEqual(['running'], [j['status'] for j in approvals.state()['jobs']])


class ApprovalsPageTest(unittest.TestCase):
    def test_the_tab_appears_only_when_the_project_configured_approvals(self):
        with mock.patch.object(approvals, 'configured', return_value=False):
            self.assertNotIn('/approvals', [href for href, _, _ in nav.items()])
        with mock.patch.object(approvals, 'configured', return_value=True):
            self.assertIn('/approvals', [href for href, _, _ in nav.items()])

    def test_the_page_uses_the_console_dialogs_and_marks_rtl_editors(self):
        self.assertIn('<!--NAV-->', PAGE)
        self.assertIn('CaddieConfirm.ask', PAGE)
        self.assertIn("lang.rtl ? 'rtl' : 'ltr'", PAGE)
        self.assertIn('/api/scripts/stream?run=', PAGE)

    def test_the_page_shows_the_check_age_the_dry_run_and_failed_job_logs(self):
        self.assertIn("' checked ' + ageText(age)", PAGE)
        self.assertIn('Dry run — nothing will be posted', PAGE)
        self.assertIn("'/api/approvals/jobs/' + encodeURIComponent(job.id) + '/log'", PAGE)
        self.assertIn('kind.require_assets', PAGE)

    def test_the_page_shows_queued_jobs_and_warns_before_retrying_a_maybe_posted_channel(self):
        self.assertIn("j.status === 'queued'", PAGE)
        self.assertIn("'may be posted'", PAGE)
        self.assertIn('Check the channel before retrying, or it may be posted twice.', PAGE)

    def test_a_failure_stays_until_dismissed_or_superseded_not_for_a_fixed_time(self):
        self.assertNotIn('30 * 60 * 1000', PAGE)
        self.assertIn('!hidden.has(j.id) && !superseded(j)', PAGE)
        self.assertIn("'Dismiss'", PAGE)

    def test_copy_text_uses_the_items_own_text_for_the_channel_when_it_has_one(self):
        self.assertIn('const own = (item.copy_text || {})[channel.id];', PAGE)
        self.assertIn("const text = own || kind.languages.map(l => item.variants[l.code])", PAGE)

    def test_the_engine_carries_no_channel_names(self):
        # Project names are guarded package-wide by test_public_package; channels are the project's too.
        source = Path(approvals.__file__).read_text().lower() + PAGE.lower()
        for word in ('facebook', 'instagram', 'telegram', 'whatsapp', 'tiktok'):
            self.assertNotIn(word, source)


def _free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


class ApprovalsHttpTest(unittest.TestCase):
    """A real worker: an assistant's draft records "agent" whatever it claims, and it cannot approve."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='caddie-approvals-')
        self.root = Path(self.temp.name).resolve()
        (self.root / '.console' / 'approvals').mkdir(parents=True)
        (self.root / '.console' / 'approvals' / 'config.json').write_text(json.dumps(CONFIG))
        port = _free_port()
        env = {**os.environ, 'CADDIE_PROJECT': str(self.root), 'CONSOLE_PORT': str(port),
               'CADDIE_PROJECTS_FILE': str(self.root / 'projects.json'),
               'CADDIE_HUB_URL': f'http://localhost:{port}/', 'CONSOLE_URL': f'http://localhost:{port}',
               'PYTHONDONTWRITEBYTECODE': '1'}
        env.pop('CADDIE_APPROVALS_ENV_FILE', None)
        self.env, self.port = env, port
        self.log = (self.root / 'server.log').open('ab')
        self.process = subprocess.Popen(caddie.command('serve', '--port', port, '--no-open'), cwd=caddie.HOME,
                                        env=env, stdout=self.log, stderr=self.log)
        self.addCleanup(self._stop)
        self.base = f'http://localhost:{port}'
        self._wait_up()

    def _wait_up(self):
        for _ in range(150):
            try:
                page = self.call('/approvals')
                break
            except OSError:
                time.sleep(.1)
        else:
            self.fail('worker did not start: ' + (self.root / 'server.log').read_text()[-2000:])
        self.token = re.search(r'window.CONSOLE_TOKEN="([^"]+)"', page).group(1)

    def _stop(self):
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.log.close()
        self.temp.cleanup()

    def call(self, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data,
                                         headers={'Content-Type': 'application/json', **(headers or {})})
        with urllib.request.urlopen(request, timeout=15) as response:
            text = response.read().decode()
            return json.loads(text) if response.headers['Content-Type'].startswith('application/json') else text

    def test_an_assistant_cannot_name_itself_and_cannot_approve(self):
        identity = self.call('/api/v1/project/identity')
        mcp_token = (self.root / '.console' / 'var' / 'mcp-token').read_text().strip()
        mcp = {'X-Console-Client': 'mcp', 'X-Console-Project': identity['project_id'],
               'X-Console-Checkout': identity['checkout_id'], 'X-Console-Token': mcp_token}
        made = self.call('/api/approvals', {'kind': 'post', 'variants': {'ar': '\u0639', 'en': 'e'},
                                            'by': 'user'}, mcp)
        self.assertEqual('agent', made['created_by'])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.call('/api/approvals/%s/approve' % made['id'], {}, mcp)
        self.assertEqual(403, caught.exception.code)
        mine = self.call('/api/approvals', {'kind': 'post', 'variants': {'ar': '\u0639', 'en': 'e'}, 'by': 'robot'},
                         {'X-Console-Token': self.token})
        self.assertEqual('user', mine['created_by'])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.call('/api/approvals/jobs/J-nope/log')
        self.assertEqual(404, caught.exception.code)

    def _real_scripts(self):
        """Check and publish scripts that really run (0.2 s each) and answer like the real ones."""
        console = self.root / '.console'
        config = json.loads(json.dumps(CONFIG))
        config['kinds']['post']['verify'] = {'script': 'post-verify', 'label': 'check'}
        (console / 'approvals' / 'config.json').write_text(json.dumps(config))
        (console / 'var').mkdir(exist_ok=True)
        (console / 'var' / 'post.env').write_text('ALPHA_TOKEN=x\n')
        (console / 'scripts').mkdir(exist_ok=True)
        answer = ("import json, os, time; time.sleep(0.2); "
                  "open(os.environ['CADDIE_APPROVAL_OUT'], 'w').write(json.dumps(%s))")
        (console / 'scripts' / 'verify.py').write_text(answer % "{'ok': True}")
        (console / 'scripts' / 'publish.py').write_text(answer % "{'results': {'alpha': {'status': 'dry_run'}}}")
        (console / 'scripts' / 'scripts.json').write_text(json.dumps({'scripts': [
            {'id': 'post-verify', 'name': 'verify', 'cmd': 'python3 .console/scripts/verify.py'},
            {'id': 'post-publish', 'name': 'publish', 'cmd': 'python3 .console/scripts/publish.py'}]}))

    def test_a_worker_killed_mid_publish_keeps_the_reported_channel_and_marks_the_rest_may_be_posted(self):
        self._real_scripts()
        console = self.root / '.console'
        (console / 'var' / 'post.env').write_text('ALPHA_TOKEN=x\nBETA_TOKEN=y\nBETA_ID=z\n')
        # Reports alpha the moment it is done, then is still busy with beta when the worker dies.
        (console / 'scripts' / 'publish.py').write_text(
            "import json, os, time\n"
            "out = os.environ['CADDIE_APPROVAL_OUT']\n"
            "open(out + '.tmp', 'w').write(json.dumps({'results': {'alpha': {'status': 'dry_run'}}}))\n"
            "os.replace(out + '.tmp', out)\n"
            "time.sleep(2.5)\n")
        (console / 'approvals' / 'config.json').write_text(json.dumps(CONFIG))   # no check step here
        user = {'X-Console-Token': self.token}
        made = self.call('/api/approvals', {'kind': 'post', 'variants': {'ar': '\u0639', 'en': 'e'},
                                            'channels': ['alpha', 'beta']}, user)
        self.call('/api/approvals/%s/approve' % made['id'], {'channels': ['alpha', 'beta']}, user)
        jobs_file = console / 'var' / 'approvals' / 'jobs.json'
        for _ in range(100):   # kill only once the script has reported alpha and is busy with beta
            job = json.loads(jobs_file.read_text())['jobs'][0]
            if job.get('run_pid') and Path(job['env']['CADDIE_APPROVAL_OUT']).is_file():
                break
            time.sleep(0.05)
        else:
            self.fail('the publish script never reported alpha')
        self.process.kill()                       # no clean shutdown, mid-publish
        self.process.wait(timeout=10)
        self.process = subprocess.Popen(caddie.command('serve', '--port', self.port, '--no-open'), cwd=caddie.HOME,
                                        env=self.env, stdout=self.log, stderr=self.log)
        self._wait_up()
        # The script dies with its worker's pty, so the restarted worker reconciles the publish it finds.
        state = self._settle(seconds=20)
        self.assertEqual(['failed'], [j['status'] for j in state['jobs']])
        item = state['items'][0]
        self.assertEqual('dry_run', item['deliveries']['alpha']['status'])
        self.assertEqual('unknown', item['deliveries']['beta']['status'])
        self.assertIn('check the channel before retrying', item['deliveries']['beta']['error'])
        self.assertEqual('FAILED', item['status'])

    def _settle(self, seconds=30):
        for _ in range(int(seconds / 0.1)):
            state = self.call('/api/approvals')
            if not any(j['status'] in ('running', 'queued') for j in state['jobs']):
                return state
            time.sleep(0.1)
        self.fail('jobs still in flight: %s' % [(j['action'], j['status']) for j in state['jobs']])

    def test_back_to_back_approves_queue_and_a_click_burst_starts_one_check_over_http(self):
        self._real_scripts()
        user = {'X-Console-Token': self.token}
        made = [self.call('/api/approvals', {'kind': 'post', 'variants': {'ar': '\u0639', 'en': 'e'},
                                             'channels': ['alpha']}, user) for _ in range(4)]
        for item in made[:3]:   # no waiting in between: the second and third checks queue
            self.call('/api/approvals/%s/approve' % item['id'], {'channels': ['alpha']}, user)
        self.assertIn('queued', [j['status'] for j in self.call('/api/approvals')['jobs']])
        statuses = []

        def click():
            try:
                self.call('/api/approvals/%s/approve' % made[3]['id'], {'channels': ['alpha']}, user)
                statuses.append(200)
            except urllib.error.HTTPError as exc:
                statuses.append(exc.code)
        burst = [threading.Thread(target=click) for _ in range(8)]
        for thread in burst:
            thread.start()
        for thread in burst:
            thread.join()
        self.assertEqual([200], [c for c in statuses if c == 200])
        self.assertEqual(7, statuses.count(400))
        state = self._settle()
        self.assertEqual([], [(j['action'], j['error']) for j in state['jobs'] if j['status'] != 'done'])
        self.assertEqual(8, len(state['jobs']))            # 4 checks + 4 publishes, nothing else
        self.assertEqual({'dry_run'}, {i['deliveries']['alpha']['status'] for i in state['items']})

    def test_approve_survives_parallel_page_polls_over_http(self):
        console = self.root / '.console'
        config = json.loads(json.dumps(CONFIG))
        config['kinds']['post']['verify'] = {'script': 'post-verify', 'label': 'check'}
        (console / 'approvals' / 'config.json').write_text(json.dumps(config))
        (console / 'var').mkdir(exist_ok=True)
        (console / 'var' / 'post.env').write_text('ALPHA_TOKEN=x\n')
        (console / 'scripts').mkdir(exist_ok=True)
        answer = ("import json, os, time; time.sleep(0.2); "
                  "open(os.environ['CADDIE_APPROVAL_OUT'], 'w').write(json.dumps(%s))")
        (console / 'scripts' / 'verify.py').write_text(answer % "{'ok': True}")
        (console / 'scripts' / 'publish.py').write_text(answer % "{'results': {'alpha': {'status': 'dry_run'}}}")
        (console / 'scripts' / 'scripts.json').write_text(json.dumps({'scripts': [
            {'id': 'post-verify', 'name': 'verify', 'cmd': 'python3 .console/scripts/verify.py'},
            {'id': 'post-publish', 'name': 'publish', 'cmd': 'python3 .console/scripts/publish.py'}]}))
        user = {'X-Console-Token': self.token}
        stop = threading.Event()
        failures = []

        def poll():
            while not stop.is_set():
                try:
                    self.call('/api/approvals')
                except Exception as exc:  # pragma: no cover - the failure being tested for
                    failures.append(exc)
        pollers = [threading.Thread(target=poll) for _ in range(4)]
        for thread in pollers:
            thread.start()
        try:
            ids = []
            for _ in range(6):
                made = self.call('/api/approvals', {'kind': 'post', 'variants': {'ar': '\u0639', 'en': 'e'},
                                                    'channels': ['alpha']}, user)
                try:
                    self.call('/api/approvals/%s/approve' % made['id'], {'channels': ['alpha']}, user)
                except urllib.error.HTTPError as exc:
                    self.fail('approve refused: %s' % exc.read().decode())
                ids.append(made['id'])
                for _ in range(100):           # the verify and the publish run one at a time
                    state = self.call('/api/approvals')
                    if not any(j['status'] == 'running' for j in state['jobs']):
                        break
                    time.sleep(0.05)
        finally:
            stop.set()
            for thread in pollers:
                thread.join()
        self.assertEqual([], failures)
        state = self.call('/api/approvals')
        self.assertEqual([], [(j['action'], j['error']) for j in state['jobs'] if j['status'] != 'done'])
        self.assertEqual(12, len(state['jobs']))
        for item in state['items']:
            self.assertEqual('dry_run', item['deliveries']['alpha']['status'], item['id'])


if __name__ == '__main__':
    unittest.main()
