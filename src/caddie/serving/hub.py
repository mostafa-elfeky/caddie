"""Project-independent entry point for the local Caddie application."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import secrets
import threading
import time
import http.client
import re
from ..projects import project_transport
from urllib.parse import parse_qs, urlsplit
import webbrowser

from ..projects import project_registry
from . import folder_browser
from ..projects import project_creation
from . import web_assets


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, value, content_type='application/json; charset=utf-8'):
        body = (json.dumps(value) if content_type.startswith('application/json') else value).encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.end_headers()
        self.wfile.write(body)

    def guard(self, mutation=False):
        hosts = {f'localhost:{self.server.server_port}', f'127.0.0.1:{self.server.server_port}'}
        if self.headers.get('Host') not in hosts:
            raise PermissionError('Use the local Caddie address.')
        origin = self.headers.get('Origin')
        if origin and origin not in {'http://' + host for host in hosts}:
            raise PermissionError('This request came from another website.')
        if mutation and not secrets.compare_digest(self.headers.get('X-Console-Token', ''), self.server.token):
            raise PermissionError('Refresh Caddie and try again.')

    def proxy_project(self):
        match = re.match(r'^/p/([a-zA-Z0-9_-]+)(/.*|\?.*|$)', self.path)
        if not match:
            return self.send(404, {'error': 'Unknown project address.'})
        saved = project_registry.status(match[1])
        if saved['status'] != 'ready':
            saved = project_registry.open_project(saved['root'])
            for _ in range(80):
                saved = project_registry.status(saved['id'])
                if saved['status'] == 'ready':
                    break
                time.sleep(.1)
            else:
                return self.send(503, {'error': 'Project is starting. Refresh in a moment.'})
        path = match[2] or '/'
        if path.startswith('?'):
            path = '/' + path
        length = int(self.headers.get('Content-Length', '0'))
        if not 0 <= length <= 2000000:
            raise ValueError('Request exceeds the 2 MB limit.')
        if self.headers.get('Transfer-Encoding'):
            raise ValueError('Chunked request bodies are not supported.')
        body = self.rfile.read(length) if length else None
        ignored = {'connection', 'transfer-encoding', 'keep-alive', 'upgrade', 'proxy-connection'}
        headers = {key: value for key, value in self.headers.items() if key.lower() not in ignored}
        connection = project_transport.UnixHTTPConnection(saved['socket'],
            self.headers['Host'], timeout=90)
        try:
            connection.request(self.command, path, body=body, headers=headers)
            response = connection.getresponse()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in ignored | {'server', 'date'}:
                    self.send_header(key, value)
            self.end_headers()
            # read1 delivers SSE events as they arrive rather than buffering the stream.
            while True:
                chunk = response.read1(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            connection.close()

    def do_GET(self):
        try:
            self.guard()
            url = urlsplit(self.path)
            if url.path.startswith('/p/'):
                return self.proxy_project()
            if url.path == '/api/hub/health':
                return self.send(200, {'application': 'caddie', 'status': 'ready'})
            if url.path == '/':
                self.send_response(302)
                self.send_header('Location', '/projects')
                self.send_header('Content-Length', '0')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                return
            if url.path == '/projects':
                page = web_assets.PAGES['projects'].read_text()
                return self.send(200, page.replace('__CADDIE_TOKEN__', self.server.token), 'text/html; charset=utf-8')
            if url.path == '/api/folders':
                return self.send(200, folder_browser.folders(parse_qs(url.query).get('path', [''])[0]))
            # The hub serves its own page's component and nothing else; a
            # project worker answers for the rest. Both read one table.
            if url.path in web_assets.HUB_ASSETS:
                asset = web_assets.ASSETS[url.path]
                return self.send(200, asset.read_text(), web_assets.content_type(asset))
            if url.path == '/api/projects/create/status':
                return self.send(200, self.server.creation_jobs.get(parse_qs(url.query).get('id', [''])[0]))
            if url.path == '/api/projects':
                return self.send(200, project_registry.projects(''))
            if url.path == '/api/projects/status':
                return self.send(200, project_registry.status(parse_qs(url.query).get('id', [''])[0]))
            self.send(404, {'error': 'Not found'})
        except PermissionError as exc:
            self.send(403, {'error': str(exc)})
        except (OSError, ValueError) as exc:
            self.send(400, {'error': str(exc)})

    def do_POST(self):
        try:
            self.guard()
            if urlsplit(self.path).path.startswith('/p/'):
                return self.proxy_project()
            self.guard(True)
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 16000:
                raise ValueError('Project details are missing or too large.')
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError('Provide a project name and folder path.')
            if self.path == '/api/projects/create':
                return self.send(202, self.server.creation_jobs.start(body.get('root'), body.get('name')))
            if self.path == '/api/projects':
                return self.send(201, project_registry.add_project(body.get('root'), body.get('name')))
            if self.path == '/api/projects/remove':
                return self.send(200, project_registry.remove_project(body.get('id'), body.get('root'), body.get('delete_data', False)))
            if self.path == '/api/projects/open':
                saved = project_registry.status(body.get('id'))
                return self.send(200, project_registry.open_project(saved['root']))
            self.send(404, {'error': 'Not found'})
        except PermissionError as exc:
            self.send(403, {'error': str(exc)})
        except (OSError, ValueError) as exc:
            self.send(400, {'error': str(exc)})


def main():
    parser = argparse.ArgumentParser(description='Caddie — your projects')
    parser.add_argument('--port', type=int, default=int(os.environ.get('CONSOLE_PORT', '7777')))
    parser.add_argument('--no-open', action='store_true')
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    server.daemon_threads = True
    server.creation_jobs = project_creation.CreationJobs()
    server.token = secrets.token_hex(32)
    os.environ['CADDIE_HUB_URL'] = f'http://localhost:{args.port}/'
    print('Caddie projects → ' + os.environ['CADDIE_HUB_URL'], flush=True)
    if not args.no_open:
        threading.Timer(.4, lambda: webbrowser.open(os.environ['CADDIE_HUB_URL'])).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
