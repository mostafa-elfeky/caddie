import concurrent.futures
import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch
from caddie.core import inspection_cache
from caddie.work import tasks
from caddie.clients import console_app
from caddie.ai import integrations
from caddie.serving import web_assets

class InspectionCacheCase(unittest.TestCase):
    def test_concurrent_reads_share_work_and_results_are_not_mutable_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls=[]
            def scan():
                calls.append(1);time.sleep(.02);return {'values':[1]}
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                results=list(pool.map(lambda _:inspection_cache.read(tmp,{'.console'},scan),range(4)))
            self.assertEqual(1,len(calls));results[0]['values'].append(2)
            self.assertEqual([1],inspection_cache.read(tmp,{'.console'},scan)['values'])
    def test_edits_additions_deletions_and_roots_invalidate_without_ttl(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as second:
            root=Path(tmp);source=root/'app.py';source.write_text('one');calls=[]
            def scan():calls.append(1);return len(calls)
            read=lambda:inspection_cache.read(root,{'.console'},scan)
            self.assertEqual(1,read());source.write_text('two');self.assertEqual(2,read())
            added=root/'new.py';added.write_text('x');self.assertEqual(3,read())
            added.unlink();self.assertEqual(4,read())
            (root/'.console').mkdir();(root/'.console/state').write_text('x');self.assertEqual(4,read())
            self.assertEqual(5,inspection_cache.read(second,{'.console'},scan))
    def test_failed_scan_is_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):inspection_cache.read(tmp,set(),lambda:(_ for _ in ()).throw(ValueError('failure')))
            self.assertEqual('ok',inspection_cache.read(tmp,set(),lambda:'ok'))

class HomePayloadCase(unittest.TestCase):
    def test_home_keeps_board_counts_and_only_five_active_titles(self):
        cards=[{'id':str(n),'title':'Card '+str(n),'status':'doing' if n<7 else 'done','updated':str(n),'notes':'x'*10000,'archived':False} for n in range(9)]
        cards.append({'id':'archived','status':'doing','archived':True})
        with patch.object(tasks,'read',return_value={'tasks':cards}),patch.object(tasks,'shots_for') as shots:
            value=tasks.overview();shots.assert_not_called()
        self.assertEqual(tasks.summarize(cards),value['summary'])
        self.assertEqual(['6','5','4','3','2'],[t['id'] for t in value['tasks']])
        self.assertLess(len(json.dumps(value)),3000)
        self.assertTrue(all('notes' not in t for t in value['tasks']))

    def test_home_initial_cards_do_not_wait_for_architecture(self):
        text=web_assets.PAGES['home'].read_text()
        body=text[text.index('async function initializeLocalHome()'):text.index('async function refreshArchitecture()')]
        script="""let current={},ready='',architectureStarted=false;
const ConsoleNav={status:()=>{}};
function setHomeReadiness(value){ready=value;}
function refreshArchitecture(){architectureStarted=true;return new Promise(()=>{});}
async function fetchJson(url){return url.includes('tasks')?{summary:{total:0},tasks:[]}:{};}
function renderTopology(){} function renderServiceSummary(){} function refreshOverview(){} function renderArchitecture(){}
const HOME_READINESS_COPY={error:'error'};
"""+body+"""
initializeLocalHome().then(result=>console.log(JSON.stringify({result,ready,architectureStarted})));"""
        output=subprocess.run(['node','-e',script],capture_output=True,text=True,timeout=5,check=True)
        self.assertEqual({'result':True,'ready':'ready','architectureStarted':True},json.loads(output.stdout))

    def test_settings_read_does_not_probe_model_by_default(self):
        with patch.object(console_app,'settings',return_value={}) as settings:
            console_app.read('project','settings');settings.assert_called_once_with(False)
            console_app.read('project','settings',{'check_model':'1'});settings.assert_called_with(True)

if __name__=='__main__':unittest.main()
