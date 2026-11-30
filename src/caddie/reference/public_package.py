"""Build a deterministic source archive without project records or private assets."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from .. import CHECKOUT, PACKAGE_DIR
from ..serving import web_assets

# Archive paths mirror the checkout: caddie/console, caddie/src/caddie/..., caddie/tests/...
ROOT_FILES=['console','LICENSE','pyproject.toml','docs/USER_GUIDE.md']


def _runtime(home):
    """Checkout-relative paths of everything the archive carries."""
    package=PACKAGE_DIR.relative_to(home)
    names=set(ROOT_FILES)
    # Every module, at the package root and in the subpackages, so a new one needs no entry here.
    names.update((package/path.relative_to(PACKAGE_DIR)).as_posix() for path in PACKAGE_DIR.rglob('*.py')
                 if '__pycache__' not in path.parts)
    names.add((package/'qa'/'e2e_executor.mjs').as_posix())  # copied into projects as .console/e2e/caddie-executor.mjs
    # Every page and asset at its place under web/, from the table the servers route by.
    names.update(path.relative_to(home).as_posix() for path in web_assets.files())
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
    # Every test, and the package markers discovery needs to recurse into the test folders.
    for path in sorted((home/'tests').rglob('*.py')):
        if '__pycache__' not in path.parts: files[path.relative_to(home).as_posix()]=path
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
    from ..projects import bootstrap
    result=bootstrap.initialize(root,'Caddie demo')
    return {**result,'next':'Inspect setup in the console, review the declared actions, and run the local preview/test.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['build','demo']);parser.add_argument('path');args=parser.parse_args()
    try: print(json.dumps(build(args.path) if args.command=='build' else demo(args.path),indent=2))
    except (OSError,ValueError) as exc: parser.exit(1,str(exc)+'\n')
