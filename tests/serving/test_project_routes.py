import unittest
import json
import shutil
import subprocess
from caddie.serving import project_routes


class ProjectRoutesTest(unittest.TestCase):
    def test_static_navigation_assets_and_dynamic_html_are_project_scoped(self):
        page = '<html><head><script src="/icons.js"></script></head><body><a href="/tasks">Tasks</a><img src="/api/shot?id=1"><form action="/api/tasks"></form><a href="http://localhost:7777/">All projects</a><a href="//example.test/a">External</a></body></html>'
        result = project_routes.scope_html(page, '/p/example')
        for attr in ['src="/p/example/icons.js"', 'href="/p/example/tasks"', 'src="/p/example/api/shot?id=1"', 'action="/p/example/api/tasks"']:
            self.assertIn(attr, result)
        self.assertIn('href="http://localhost:7777/"', result)
        self.assertIn('href="//example.test/a"', result)
        self.assertLess(result.index('window.CADDIE_PROJECT_PREFIX'), result.index('/p/example/icons.js'))

    def test_direct_server_pages_keep_their_existing_links(self):
        page = '<head></head><a href="/tasks">Tasks</a>'
        self.assertEqual(page, project_routes.scope_html(page, ''))

    @unittest.skipUnless(shutil.which('node'), 'Node is needed to exercise browser routing')
    def test_browser_requests_streams_and_history_keep_the_project_path(self):
        setup = r"""
const assert = require('node:assert/strict');
const calls = [];
global.window = {CADDIE_PROJECT_PREFIX:'/p/alpha', fetch:(url)=>calls.push(['fetch',url]),
  EventSource:class {constructor(url){this.url=url;}}};
global.history = {pushState:(state,unused,url)=>calls.push(['push',url]),
                  replaceState:(state,unused,url)=>calls.push(['replace',url])};
global.document = {documentElement:{},addEventListener:()=>{}};
global.MutationObserver = class {observe(){}};
"""
        checks = r"""
window.fetch('/api/tasks');
window.fetch('/p/beta/api/tasks');
window.fetch('https://example.test/api');
assert.equal(new window.EventSource('/api/scripts/stream?run=one').url,'/p/alpha/api/scripts/stream?run=one');
history.replaceState(null,'','/tasks?card=T-1');
history.pushState(null,'','/p/alpha/qa');
history.replaceState(null,'','?env=local');
assert.deepEqual(calls,[['fetch','/p/alpha/api/tasks'],['fetch','/p/beta/api/tasks'],
 ['fetch','https://example.test/api'],['replace','/p/alpha/tasks?card=T-1'],
 ['push','/p/alpha/qa'],['replace','?env=local']]);
"""
        result = subprocess.run([shutil.which('node'), '-e', setup + project_routes._ROUTING + checks],capture_output=True,text=True)
        self.assertEqual(0,result.returncode,result.stderr)
