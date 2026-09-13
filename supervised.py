"""Scoped checkpoints, durable local workflows, and separately hosted project switching."""
from __future__ import annotations
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid

import bootstrap
import policy
import project
import runner
import workspace as w


def _path(name):
    root=Path(project.ROOT).resolve()
    if not isinstance(name,str) or Path(name).is_absolute() or '..' in Path(name).parts or Path(name).parts[:1] == ('.git',) or Path(name).parts[:2] == ('.console', 'var'):
        raise ValueError('Choose explicit relative project files; repository internals and runtime files are excluded')
    path=root/name
    if not path.resolve().is_relative_to(root) or path.is_symlink(): raise ValueError('Checkpoint files must remain inside this checkout without symlinks')
    if any(p.is_symlink() for p in path.parents if p.is_relative_to(root)): raise ValueError('Checkpoint parent is a symlink')
    return path


def _content(path):
    if not path.exists(): return None
    if not path.is_file() or path.stat().st_size>1000000: raise ValueError('Checkpoint files must be ordinary files no larger than1MB')
    return base64.b64encode(path.read_bytes()).decode()


def _hash(content):
    return hashlib.sha256(content.encode()).hexdigest() if content is not None else None


def state():
    with w.database() as conn:
        checkpoints=[{k:v for k,v in c.items() if k!='contents'} for c in w.rows(conn,'checkpoint')][-50:]
        workflows=w.rows(conn,'workflow')[-30:]
        projects=w.rows(conn,'project_connection')[-30:]
    for item in workflows:
        if item.get('owner') != os.getpid() and item.get('status') in {'running','starting'}:
            item['status']='disconnected'
            item['note']='Previous workflow owner is unavailable. Inspect durable run IDs before restarting.'
    for item in projects:
        observed='unavailable'
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{int(item["port"])}/api/v1/project/identity',timeout=.5) as response:
                actual=json.load(response)
            observed='ready' if all(actual.get(k)==item['identity'].get(k) for k in ('project_id','checkout_id')) else 'identity_mismatch'
        except (OSError,ValueError):
            pass
        if item.get('status')!=observed:
            with w.database() as conn: item.update(w.put(conn,'project_connection',item['id'],{**item,'status':observed}))
    return {'identity':w.identity(),'checkpoints':checkpoints,'workflows':workflows,'projects':projects,
            'restore_limits':'Only explicitly captured files are restored after an exact preview. Database state, ignored external files, and unrelated changes are not rolled back.'}


def read(section,args=None):
    args=args or {}
    if section=='state': return state()
    if section=='checkpoint.preview':
        with w.database() as conn: saved=w.get(conn,'checkpoint',w._required(args,'id',200))
        if not saved: raise ValueError('Checkpoint not found')
        changes=[]
        for name,content in saved['contents'].items():
            current=_content(_path(name))
            changes.append({'path':name,'current_digest':_hash(current),'restore_digest':_hash(content),
                            'operation':'delete' if content is None else 'create' if current is None else 'replace', 'changed':current!=content})
        digest=hashlib.sha256(json.dumps([saved['id'],changes,w.identity()],sort_keys=True).encode()).hexdigest()
        return {'checkpoint_id':saved['id'],'changes':changes,'digest':digest,'limits':state()['restore_limits']}
    if section=='workflow.preview':
        target=w._required(args,'script',200);scripts={s['id']:s for s in runner.load_scripts()};order=[];visiting=set()
        def visit(key):
            if key in visiting: raise ValueError('Registered workflow contains a dependency cycle')
            if key in order: return
            if key not in scripts: raise ValueError('A required registered action is missing: '+key)
            visiting.add(key)
            deps=scripts[key].get('depends_on',[])
            if not isinstance(deps,list) or len(deps)>20: raise ValueError('depends_on must list up to20 registered action IDs')
            for dep in deps: visit(dep)
            visiting.remove(key);order.append(key)
        visit(target)
        views=[policy.describe(scripts[k]) for k in order]
        return {'target':target,'steps':views,'digest':hashlib.sha256(json.dumps(views,sort_keys=True).encode()).hexdigest(),
                'note':'Dependencies start in order. TCP readiness, HTTP readiness, and completed checks are recorded separately.'}
    raise ValueError('Unknown supervision read')


def _mutate(conn,action,args,actor):
    if actor!='user': raise ValueError('Supervised filesystem and project operations require a user action')
    if action=='checkpoint.capture':
        paths=args.get('paths')
        if not isinstance(paths,list) or not 1<=len(paths)<=20: raise ValueError('Choose1to20 explicit files for this checkpoint')
        contents={name:_content(_path(name)) for name in paths}
        if sum(len(v or '') for v in contents.values())>10000000: raise ValueError('Checkpoint exceeds10MB')
        record=w.put(conn,'checkpoint',uuid.uuid4().hex,{'title':w._required(args,'title',200),'contents':contents,'modes':{name:(_path(name).stat().st_mode & 0o777) if _path(name).exists() else None for name in paths},
                     'files':[{'path':k,'digest':_hash(v)} for k,v in contents.items()],'actor':actor})
        return {k:v for k,v in record.items() if k!='contents'}
    if action=='checkpoint.restore':
        saved=w.get(conn,'checkpoint',w._required(args,'id',200))
        if not saved: raise ValueError('Checkpoint not found')
        changes=[];before={}
        for name,content in saved['contents'].items():
            current=_content(_path(name));before[name]=current
            changes.append({'path':name,'current_digest':_hash(current),'restore_digest':_hash(content),
                            'operation':'delete' if content is None else 'create' if current is None else 'replace','changed':current!=content})
        digest=hashlib.sha256(json.dumps([saved['id'],changes,w.identity()],sort_keys=True).encode()).hexdigest()
        if args.get('digest')!=digest: raise ValueError('Files changed after the restore preview; review again')
        # Write a durable recovery file before touching any target. It survives a DB rollback/process crash.
        recovery=Path(project.DATA)/'var'/'checkpoint-recovery'/str(uuid.uuid4())
        if not recovery.resolve().is_relative_to(Path(project.ROOT).resolve()) or any(p.is_symlink() for p in recovery.parents if p.is_relative_to(Path(project.ROOT))): raise ValueError('Recovery directory may not escape the project or follow symlinks')
        recovery.mkdir(parents=True,exist_ok=True)
        restore_path=recovery/'before.json'
        restore_path.write_text(json.dumps({'checkpoint':saved['id'],'contents':before}));os.chmod(restore_path,0o600)
        restored=[]
        try:
            for name,content in saved['contents'].items():
                path=_path(name)
                if before[name]==content: continue
                if content is None:
                    path.unlink()
                else:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    fd,tmp=tempfile.mkstemp(prefix='.checkpoint-',dir=path.parent)
                    try:
                        with os.fdopen(fd,'wb') as stream: stream.write(base64.b64decode(content))
                        os.chmod(tmp,saved.get('modes',{}).get(name) or (path.stat().st_mode & 0o777 if path.exists() else 0o644))
                        os.replace(tmp,path)
                    finally:
                        if os.path.exists(tmp): os.unlink(tmp)
                restored.append(name)
        except OSError as exc:
            raise ValueError(f'Restore interrupted after {len(restored)} files. Original contents are retained at {recovery}; review recovery before retrying: {exc}') from exc
        return {'id':saved['id'],'restored':restored,'recovery':str(recovery),'unrelated_files_preserved':True}
    if action=='project.open':
        root=Path(w._required(args,'root',2000)).expanduser().resolve()
        port=args.get('port')
        if not root.is_dir() or not isinstance(port,int) or not 1024<=port<=65535: raise ValueError('Choose an existing project directory and a port from1024to65535')
        if not (root/'.console/config.json').is_file(): raise ValueError('Initialize this folder with console init before opening it')
        if runner.port_open(port): raise ValueError('This port is already in use; choose another port or open its existing console')
        ident=bootstrap.identity(root)
        command=[sys.executable,str(Path(__file__).resolve().parent/'serve.py'),'--port',str(port),'--no-open']
        env={**os.environ,'COCKPIT_PROJECT':str(root),'CONSOLE_HOST':'127.0.0.1','CONSOLE_PORT':str(port)}
        log=Path(project.DATA)/'var'/f'project-{ident["checkout_id"]}.log'
        with log.open('ab') as stream: proc=subprocess.Popen(command,env=env,cwd=root,stdout=stream,stderr=stream,start_new_session=True)
        return w.put(conn,'project_connection',ident['checkout_id'],{'identity':ident,'port':port,'url':f'http://localhost:{port}/studio','pid':proc.pid,'status':'starting','log':str(log)})
    raise ValueError('Unknown supervision action')


def mutate(action,args,actor='user'):
    if action.startswith('workflow.'):
        return workflow(action,args,actor)
    return w.change(action,args,actor,_mutate)


def workflow(action,args,actor):
    if any(args.get(k)!=w.identity()[k] for k in ('project_id','checkout_id')): raise ValueError('Project identity mismatch')
    if action=='workflow.stop':
        with w.database() as conn:
            item=w.revised(conn,'workflow',args)
            result=w.put(conn,'workflow',item['id'],{**item,'cancel_requested':True})
        return result
    if action!='workflow.start': raise ValueError('Unknown workflow action')
    view=read('workflow.preview',args)
    if args.get('digest')!=view['digest']: raise ValueError('Workflow configuration changed; review again')
    approvals=args.get('approvals',{})
    task_id=args.get('task_id')
    if task_id: w.task(task_id)
    # Validate all approval bindings before starting the first dependency, without consuming them.
    for step in view['steps']:
        policy.authorize(runner.find_script(step['script_id']),approval=approvals.get(step['script_id']),consume=False)
    key=uuid.uuid4().hex
    with w.database() as conn:
        item=w.put(conn,'workflow',key,{'steps':view['steps'],'status':'starting','runs':[],'owner':os.getpid(),'task_id':task_id,'cancel_requested':False})
    threading.Thread(target=_execute,args=(key,approvals),daemon=True).start()
    return item


def _execute(key,approvals):
    try:
        with w.database() as conn: item=w.get(conn,'workflow',key)
        for step in item['steps']:
            with w.database() as conn:
                item=w.get(conn,'workflow',key)
                if item['cancel_requested']:
                    w.put(conn,'workflow',key,{**item,'status':'cancelled'});return
            run,note=runner.start_script(step['script_id'],approval=approvals.get(step['script_id']),task_id=item.get('task_id'))
            if not run: raise ValueError(note)
            owned=note!='already running'
            with w.database() as conn:
                item=w.get(conn,'workflow',key);w.put(conn,'workflow',key,{**item,'status':'running','current_step':step['script_id'],'runs':item['runs']+[{'run_id':run.id,'owned':owned}]})
            script=runner.find_script(step['script_id']);deadline=time.time()+60
            while not run.done:
                with w.database() as conn: item=w.get(conn,'workflow',key)
                if item['cancel_requested']:
                    if owned: run.stop()
                    with w.database() as conn: w.put(conn,'workflow',key,{**item,'status':'cancelled'})
                    return
                if script.get('service'):
                    if script.get('port') and runner.port_open(script['port']):
                        health=script.get('health_path')
                        if health:
                            if not isinstance(health,str) or not health.startswith('/') or health.startswith('//'): raise ValueError('health_path must be a local URL path')
                            try:
                                with urllib.request.urlopen(f'http://127.0.0.1:{int(script["port"])}'+health,timeout=2) as response:
                                    ready=200<=response.status<300
                            except OSError: ready=False
                            if not ready:
                                if time.time()>deadline: raise ValueError('HTTP readiness did not pass; the port alone is not readiness')
                                time.sleep(.5);continue
                        with w.database() as conn: w.put(conn,'workflow',key,{**item,'readiness':'http' if health else 'tcp_only_feature_unverified'})
                        break
                    if time.time()>deadline: raise ValueError('Service readiness timed out or has no configured port')
                time.sleep(.25)
            if run.done and run.exit_code!=0: raise ValueError('Workflow step failed: '+step['script_id'])
        with w.database() as conn:
            item=w.get(conn,'workflow',key);w.put(conn,'workflow',key,{**item,'status':'completed'})
    except Exception as exc:
        with w.database() as conn:
            item=w.get(conn,'workflow',key);w.put(conn,'workflow',key,{**item,'status':'failed','error':w.redact(str(exc))})
