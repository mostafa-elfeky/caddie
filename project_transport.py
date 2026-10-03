"""Private local sockets behind the single public Caddie HTTP server."""
import hashlib
import http.client
import os
from pathlib import Path
import socket
from socketserver import ThreadingUnixStreamServer


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path, host='localhost:7777', timeout=5):
        super().__init__(host, timeout=timeout)
        self.path = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


class ProjectServer(ThreadingUnixStreamServer):
    daemon_threads = True


def socket_path(registry, project_id):
    # Keep paths short enough for macOS's Unix socket limit, private to this user.
    directory = Path('/tmp') / ('caddie-' + str(os.getuid()))
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_uid != os.getuid():
        raise ValueError('Caddie socket directory must belong to the current user.')
    directory.chmod(0o700)
    key = hashlib.sha256((str(Path(registry).resolve()) + ':' + project_id).encode()).hexdigest()[:24]
    return directory / (key + '.sock')
