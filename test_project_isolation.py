"""Exercise two real project servers through the independent project hub."""
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request


class ProjectIsolationTest(unittest.TestCase):
    def test_hub_add_open_restart_and_cross_project_isolation(self):
        engine = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='caddie-isolation-') as directory:
            root = Path(directory).resolve()
            registry_file = root / 'registry/projects.json'
            env = {**os.environ, 'CADDIE_PROJECTS_FILE': str(registry_file), 'PYTHONDONTWRITEBYTECODE': '1'}
            env.pop('CADDIE_PROJECT', None)
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
            hub_url = f'http://localhost:{port}'
            processes = []
            log = (root / 'servers.log').open('ab')

            def launch_hub():
                process = subprocess.Popen([sys.executable, str(engine / 'hub.py'), '--port', str(port), '--no-open'],
                                           cwd=engine, env=env, stdout=log, stderr=log)
                processes.append(process)
                return process

            def request(url, body=None, token=None):
                headers = {'Content-Type': 'application/json'}
                if token: headers['X-Console-Token'] = token
                req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=headers)
                with urllib.request.urlopen(req, timeout=5) as response:
                    data = response.read().decode()
                    return json.loads(data) if response.headers['Content-Type'].startswith('application/json') else data

            def wait(call, predicate=lambda result: bool(result)):
                last = None
                for _ in range(80):
                    try:
                        last = call()
                        if predicate(last): return last
                    except OSError: pass
                    time.sleep(.1)
                self.fail('Local server did not become ready: ' + str(last))

            hub = launch_hub()
            try:
                page = wait(lambda: request(hub_url + '/'))
                token = re.search("const token='([^']+)'", page).group(1)
                self.assertIn('<title>Caddie — Projects</title>', page)
                self.assertEqual([], request(hub_url + '/api/projects')['projects'])
                folder_list = request(hub_url + '/api/folders?path=' + str(root))
                self.assertEqual(str(root), folder_list['path'])
                self.assertIn('Choose project folder', request(hub_url + '/folder-picker.js'))
                self.assertIn('.folder-browser', request(hub_url + '/folder-picker.css'))
                denied_request = urllib.request.Request(hub_url + '/api/folders', headers={'Origin':'https://example.test'})
                with self.assertRaises(urllib.error.HTTPError) as cross_origin:
                    urllib.request.urlopen(denied_request)
                self.assertEqual(403, cross_origin.exception.code)
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    request(hub_url + '/api/projects', {'name': 'Blocked', 'root': str(root)})
                self.assertEqual(403, denied.exception.code)
                opened = []
                for name in ['Alpha', 'Beta']:
                    folder = root / name; folder.mkdir()
                    creation = request(hub_url + '/api/projects/create', {'name': name, 'root': str(folder)}, token)
                    created = wait(lambda: request(hub_url + '/api/projects/create/status?id=' + creation['id']), lambda r: r['status'] != 'running')
                    self.assertEqual('done', created['status'], created.get('error'))
                    self.assertTrue(all(step['state'] == 'done' for step in created['steps']))
                    added = created['project']
                    # Each project owns a different declared service/test command.
                    (folder / '.console/scripts/scripts.json').write_text(json.dumps({'scripts': [
                        {'id': 'check', 'name': name + ' check', 'cmd': 'echo ' + name, 'env': 'Local'}]}))
                    started = request(hub_url + '/api/projects/open', {'id': added['id']}, token)
                    ready = wait(lambda: request(hub_url + '/api/projects/status?id=' + added['id']), lambda r: r['status'] == 'ready')
                    self.assertNotIn('port', ready)
                    self.assertTrue(Path(ready['socket']).is_socket())
                    self.assertTrue(ready['url'].startswith(hub_url + '/p/'))
                    base = ready['url'].rstrip('/')
                    project_page = request(base + '/')
                    project_token = re.search(r'window.CONSOLE_TOKEN="([^"]+)"', project_page).group(1)
                    ident = request(base + '/api/v1/project/identity')
                    self.assertEqual(name, ident['name'])
                    self.assertIn('href="/p/' + ready['id'] + '/scripts', project_page)
                    self.assertIn('window.CADDIE_PROJECT_PREFIX="/p/' + ready['id'] + '"', project_page)
                    self.assertEqual(str(folder), ident['root'])
                    self.assertEqual(str(folder), request(base + '/api/folders?path=' + str(folder))['path'])
                    self.assertIn('Choose project folder', request(base + '/folder-picker.js'))
                    opened.append((added, ready, base, project_token, ident))
                a, b = opened
                self.assertNotEqual(a[1]['socket'], b[1]['socket'])
                self.assertNotEqual(a[2], b[2])
                request(a[2] + '/api/tasks', {'title': 'Only Alpha'}, a[3])
                self.assertEqual(['Only Alpha'], [t['title'] for t in request(a[2] + '/api/tasks')['tasks']])
                self.assertEqual([], request(b[2] + '/api/tasks')['tasks'])
                self.assertEqual(['Alpha check'], [s['name'] for s in request(a[2] + '/api/scripts/state')['scripts']])
                self.assertEqual(['Beta check'], [s['name'] for s in request(b[2] + '/api/scripts/state')['scripts']])
                with self.assertRaises(urllib.error.HTTPError) as wrong_project:
                    request(b[2] + '/api/v1/project/settings.save', {**a[4], 'changes': {}}, b[3])
                self.assertEqual(400, wrong_project.exception.code)
                run = request(a[2] + '/api/scripts/run', {'script': 'check'}, a[3])['run']
                wait(lambda: request(a[2] + '/api/scripts/state'),
                     lambda state: any(r['id'] == run['id'] and r['status'] != 'running' for r in state['runs']))
                self.assertEqual([], request(b[2] + '/api/scripts/state')['runs'])
                with urllib.request.urlopen(a[2] + '/api/scripts/stream?run=' + run['id'], timeout=5) as stream:
                    events = stream.read().decode()
                self.assertIn('Alpha', events)
                self.assertIn('event: end', events)
                with self.assertRaises(urllib.error.HTTPError) as wrong_token:
                    request(b[2] + '/api/tasks', {'title': 'Must not land in Beta'}, a[3])
                self.assertEqual(403, wrong_token.exception.code)
                self.assertEqual([], request(b[2] + '/api/tasks')['tasks'])
                req = urllib.request.Request(a[2] + '/api/tasks', headers={'Origin': 'https://example.test'})
                with self.assertRaises(urllib.error.HTTPError) as cross_origin_project:
                    urllib.request.urlopen(req)
                self.assertEqual(403, cross_origin_project.exception.code)
                mcp_request = {'jsonrpc':'2.0','id':1,'method':'tools/call','params':{
                    'name':'console_read','arguments':{'domain':'project','section':'identity'}}}
                mcp_env = {**env,'CADDIE_PROJECT':a[0]['root'],'CONSOLE_PORT':str(port)}
                mcp = subprocess.run([sys.executable,str(engine/'mcp_server.py')],
                                     input=json.dumps(mcp_request)+'\n',text=True,capture_output=True,
                                     env=mcp_env,cwd=engine,check=True,timeout=10)
                identity_result = json.loads(mcp.stdout)['result']
                self.assertFalse(identity_result['isError'])
                self.assertEqual(a[0]['root'],identity_result['structuredContent']['root'])
                again = request(b[2] + '/api/v1/supervised/projects')['projects']
                self.assertEqual({'Alpha', 'Beta'}, {p['name'] for p in again})
                hub.terminate(); hub.wait(timeout=5)
                hub = launch_hub()
                wait(lambda: request(hub_url + '/api/projects'))
                self.assertEqual(2, len(request(hub_url + '/api/projects')['projects']))
                self.assertEqual('Alpha', request(a[2] + '/api/v1/project/identity')['name'])
                self.assertEqual('Beta', request(b[2] + '/api/v1/project/identity')['name'])
                # Removal stops a real worker; keeping data permits a lossless re-add.
                token = re.search("const token='([^']+)'", request(hub_url + '/projects')).group(1)
                source_file = Path(a[0]['root'])/'keep.txt';source_file.write_text('source stays')
                with self.assertRaises(urllib.error.HTTPError) as no_auth:
                    request(hub_url + '/api/projects/remove', {'id':a[0]['id'],'root':a[0]['root']})
                self.assertEqual(403,no_auth.exception.code)
                scripts_path = Path(a[0]['root'])/'.console/scripts/scripts.json'
                scripts_value = json.loads(scripts_path.read_text())
                scripts_value['scripts'].append({'id':'hold','name':'Long service','cmd':'sleep 60','service':True,'env':'Local'})
                scripts_path.write_text(json.dumps(scripts_value))
                active = request(a[2]+'/api/scripts/run', {'script':'hold'}, a[3])['run']
                self.assertEqual('running',active['status'])
                removed = request(hub_url + '/api/projects/remove', {'id':a[0]['id'],'root':a[0]['root']}, token)
                process_state = subprocess.run(['ps','-p',str(active['pid']),'-o','stat='],capture_output=True,text=True).stdout.strip()
                self.assertTrue(not process_state or process_state.startswith('Z'),process_state)
                self.assertTrue(removed['data_kept'])
                self.assertFalse(Path(a[1]['socket']).exists())
                self.assertTrue((Path(a[0]['root'])/'.console').is_dir())
                self.assertEqual(['Beta'],[item['name'] for item in request(hub_url + '/api/projects')['projects']])
                request(hub_url + '/api/projects', {'name':'Alpha','root':a[0]['root']}, token)
                request(hub_url + '/api/projects/open', {'id':a[0]['id']}, token)
                wait(lambda:request(hub_url + '/api/projects/status?id='+a[0]['id']),lambda r:r['status']=='ready')
                self.assertEqual(['Only Alpha'],[t['title'] for t in request(a[2]+'/api/tasks')['tasks']])
                removed = request(hub_url + '/api/projects/remove', {'id':a[0]['id'],'root':a[0]['root'],'delete_data':True}, token)
                self.assertTrue(removed['data_deleted'])
                self.assertFalse((Path(a[0]['root'])/'.console').exists())
                self.assertEqual('source stays',source_file.read_text())
                self.assertEqual('Beta', request(b[2] + '/api/v1/project/identity')['name'])
            finally:
                if registry_file.exists():
                    for item in json.loads(registry_file.read_text()).get('projects', []):
                        if item.get('pid'):
                            try: os.kill(item['pid'], signal.SIGTERM)
                            except ProcessLookupError: pass
                for process in processes:
                    if process.poll() is None: process.terminate()
                    process.wait(timeout=5)
                log.close()


if __name__ == '__main__':
    unittest.main()
