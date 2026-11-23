"""Build a deterministic source archive without project records or private assets."""
from __future__ import annotations
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit
import zipfile

from . import CHECKOUT, PACKAGE_DIR, WEB_DIR

# Archive paths mirror the checkout: caddie/console, caddie/src/caddie/..., caddie/tests/...
ROOT_FILES=['console','LICENSE','pyproject.toml','docs/USER_GUIDE.md']
PAGES=['home.html','scripts.html','logs.html','docs.html','notes.html','skills.html','settings.html','projects.html']
# Served by name rather than linked from a page.
ASSETS=['project-routing.js','voice-capture.js','voice-capture.css','voice-worker.js']


class _PageAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.references = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'script' and attributes.get('src'):
            self.references.add(attributes['src'])
        if tag == 'link' and 'stylesheet' in attributes.get('rel', '').split() and attributes.get('href'):
            self.references.add(attributes['href'])


def _page_assets(page):
    parser = _PageAssets()
    parser.feed(page.read_text(encoding='utf-8'))
    assets = set()
    for reference in parser.references:
        parsed = urlsplit(reference)
        if parsed.scheme or parsed.netloc:
            continue
        name = unquote(parsed.path).lstrip('/')
        path = Path(name)
        if not name or path.is_absolute() or '..' in path.parts or path.suffix not in ('.css', '.js'):
            continue
        assets.add(path.as_posix())
    return assets


def _runtime(home):
    """Checkout-relative paths of everything the archive carries."""
    package=PACKAGE_DIR.relative_to(home)
    web=WEB_DIR.relative_to(home)
    names=set(ROOT_FILES)
    names.update(str(package/path.name) for path in PACKAGE_DIR.glob('*.py'))
    names.add(str(package/'e2e_executor.mjs'))  # copied into projects as .console/e2e/caddie-executor.mjs
    names.update(str(web/name) for name in PAGES+ASSETS)
    names.update(str(web/path.name) for path in WEB_DIR.iterdir() if path.is_file() and path.suffix in ('.html','.css','.js'))
    for name in PAGES:
        names.update(str(web/asset) for asset in _page_assets(WEB_DIR/name))
    return sorted(names)


def build(destination):
    destination=Path(destination).expanduser().resolve()
    if destination.exists(): raise ValueError('Choose a new archive path; existing artifacts are preserved')
    if CHECKOUT is None: raise ValueError('Build the archive from a Caddie source checkout')
    home=CHECKOUT
    runtime=_runtime(home)
    missing=[name for name in runtime if not (home/name).is_file()]
    if missing: raise ValueError('Required runtime files are missing: '+', '.join(missing))
    files={name:home/name for name in runtime}
    for path in sorted((PACKAGE_DIR/'bundled_skills').glob('*/SKILL.md')): files[str(path.relative_to(home))]=path
    for path in sorted((home/'tests').glob('test_*.py')): files[str(path.relative_to(home))]=path
    if any(path.is_symlink() or not path.resolve().is_relative_to(home.resolve()) or any(p.is_symlink() for p in path.parents if p.is_relative_to(home)) for path in files.values()): raise ValueError('Package sources must be owned regular files without symlinks or external paths')
    contents={name:path.read_bytes() for name,path in files.items()}
    manifest={name:hashlib.sha256(content).hexdigest() for name,content in contents.items()}
    destination.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED) as archive:
        for name,path in sorted(files.items()):
            info=zipfile.ZipInfo('caddie/'+name,(2026,9,12,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=(0o755 if name=='console' else 0o644)<<16
            archive.writestr(info,contents[name])
        info=zipfile.ZipInfo('caddie/MANIFEST.json',(2026,9,12,0,0,0))
        archive.writestr(info,json.dumps({'version':'0.1.0-dev','name':'Caddie','license':'MIT','files':manifest},indent=2))
    return {'path':str(destination),'files':len(files)+1,'sha256':hashlib.sha256(destination.read_bytes()).hexdigest(),
            'qualification':'Development source artifact; publication channel and platform/client qualification remain release gates.'}


def demo(root):
    root=Path(root).resolve()
    if not root.is_dir() or any(root.iterdir()): raise ValueError('Choose an existing empty directory for the demo')
    (root/'package.json').write_text(json.dumps({'name':'caddie-demo','private':True,'engines':{'node':'>=20'},'caddie':{'preview_port':5180,'health_path':'/'},'scripts':{
        'dev':'node server.js','test':'node --test app.test.js','demo-failure':'node -e "console.error(\'FAIL: seeded example; open app.test.js to investigate\'); process.exit(1)"'}},indent=2))
    (root/'server.js').write_text("""const http = require('node:http');
function createServer() {
  return http.createServer((req, res) => {
    if (req.url === '/health') { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify({status:'ready'})); return; }
    if (req.url !== '/') { res.writeHead(404); res.end('Not found'); return; }
    res.setHeader('Content-Type','text/html; charset=utf-8');
    res.end('<!doctype html><html><head><title>Caddie demo</title></head><body><h1>Your local demo is running</h1><p>This is a local preview.</p></body></html>');
  });
}
module.exports = { createServer };
if (require.main === module) createServer().listen(Number(process.env.PORT||5180),'127.0.0.1',()=>console.log('Preview: http://localhost:'+(process.env.PORT||5180)));
""")
    (root/'app.test.js').write_text("""const test = require('node:test');
const assert = require('node:assert/strict');
const { once } = require('node:events');
const { createServer } = require('./server');
test('demo serves the preview, readiness, and a real not-found response', async t => {
  const server=createServer(); server.listen(0,'127.0.0.1'); await once(server,'listening');
  t.after(()=>new Promise(resolve=>server.close(resolve)));
  const base='http://127.0.0.1:'+server.address().port;
  const home=await fetch(base+'/'); assert.equal(home.status,200); assert.match(await home.text(),/Your local demo is running/);
  const health=await fetch(base+'/health'); assert.deepEqual(await health.json(),{status:'ready'});
  const missing=await fetch(base+'/missing'); assert.equal(missing.status,404);
});
""")
    from . import bootstrap
    result=bootstrap.initialize(root,'Caddie demo')
    return {**result,'next':'Inspect setup in the console, review the declared actions, and run the local preview/test.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['build','demo']);parser.add_argument('path');args=parser.parse_args()
    try: print(json.dumps(build(args.path) if args.command=='build' else demo(args.path),indent=2))
    except (OSError,ValueError) as exc: parser.exit(1,str(exc)+'\n')
