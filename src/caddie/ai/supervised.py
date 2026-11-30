"""Git restore points, durable local workflows, and safe project switching."""
from __future__ import annotations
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

from ..projects import bootstrap
from ..qa import build
from ..core import policy
from ..core import project
from ..projects import project_registry
from ..run import runner
from ..qa import store
from ..work import tasks
from ..work import workspace as w


RESTORE_POINT_REF='refs/caddie/restore-points'
RECOVERY_REF='refs/caddie/restore-recovery'
RESTORE_LIMITS=('A restore point covers project files Git does not ignore, including uncommitted and untracked files. '
                'It does not include database state, ignored files, or anything outside the project.')
DOCK_ACTIONS={'script.run','card.create','card.move','qa.record'}


def _git_root():
    root=Path(project.ROOT).resolve()
    try:
        result=subprocess.run(['git','-C',str(root),'rev-parse','--show-toplevel'],capture_output=True,text=True,timeout=10,check=True)
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError('Restore points require this project folder to be a Git repository. Initialize Git, then try again.') from exc
    if Path(result.stdout.strip()).resolve()!=root:
        raise ValueError('Restore points require the project root itself to be the Git repository root.')
    return root


def _git(root,*args,env=None):
    try:
        return subprocess.run(['git','-C',str(root),*args],capture_output=True,timeout=30,check=True,env=env).stdout
    except FileNotFoundError as exc:
        raise ValueError('Restore points need Git, but the git executable is not available.') from exc
    except subprocess.CalledProcessError as exc:
        detail=exc.stderr.decode(errors='replace').strip().splitlines()
        raise ValueError('Git could not save or restore this project'+(': '+detail[-1] if detail else '.')) from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError('Git did not finish the restore-point operation within 30 seconds.') from exc


def _snapshot_tree(root):
    """Write the worktree to a temporary index without touching the real index."""
    fd,index=tempfile.mkstemp(prefix='caddie-index-')
    os.close(fd);os.unlink(index)
    env={**os.environ,'GIT_INDEX_FILE':index}
    try:
        try: _git(root,'read-tree','HEAD',env=env)
        except ValueError: _git(root,'read-tree','--empty',env=env)
        _git(root,'add','-A','--','.',env=env)
        _git(root,'rm','-r','--cached','--ignore-unmatch','--','.console/var',env=env)
        return _git(root,'write-tree',env=env).decode().strip()
    finally:
        if os.path.exists(index): os.unlink(index)


def _tree_files(root,tree):
    raw=_git(root,'ls-tree','-r','-z','--name-only',tree).decode(errors='replace')
    return [name for name in raw.split('\0') if name]


def _tree_changes(root,saved,current):
    fields=_git(root,'diff','--name-status','--no-renames','-z',saved,current).decode(errors='replace').split('\0')
    changes=[]
    for index in range(0,len(fields)-1,2):
        status,name=fields[index],fields[index+1]
        operation={'A':'delete','D':'create'}.get(status[:1],'replace')
        changes.append({'path':name,'operation':operation})
    return changes


def restore_points_state():
    try:
        _git_root();available=True;reason=''
    except ValueError as exc:
        available=False;reason=str(exc)
    with w.database() as conn:
        points=w.rows(conn,'restore_point')[-50:]
    return {'available':available,'reason':reason,'points':points,'limits':RESTORE_LIMITS}


def create_restore_point(actor='user',conn=None):
    """Capture the current project tree; T-0415 calls this before agent mutation."""
    root=_git_root();tree=_snapshot_tree(root);key=uuid.uuid4().hex
    files=_tree_files(root,tree)
    _git(root,'update-ref',f'{RESTORE_POINT_REF}/{key}',tree)
    created=time.time()
    value={'title':time.strftime('Restore point · %Y-%m-%d %H:%M:%S',time.localtime(created)),
           'tree':tree,'file_count':len(files),'created_at':created,'actor':actor}
    if conn is not None: return w.put(conn,'restore_point',key,value)
    with w.database() as owned_conn: return w.put(owned_conn,'restore_point',key,value)


def dock_preview(action,args):
    """Return the exact, redacted mutation a dock user must approve."""
    if action not in DOCK_ACTIONS: raise ValueError('The dock cannot perform that action')
    args=w.redact(args or {})
    if action=='script.run':
        script=runner.find_script(args.get('script'))
        if not script: raise ValueError('Unknown registered script')
        review=policy.describe(script,args.get('options'))
        if __import__('re').search(r'(^|[;&|]\s*)docker\s+(?:start|stop|restart|exec)\b',str(review.get('command','')),__import__('re').I):
            raise ValueError('Docker lifecycle and exec actions are not available in the dock')
        shown={'action':action,'title':'Run '+review['name'],'command':review['command'],
               'cwd':review['cwd'],'environment':review['environment'],'options':review['options']}
    elif action=='card.create':
        title=w._required(args,'title',300)
        shown={'action':action,'title':'File card','card':{'title':title,'notes':w.clean(args.get('notes',''),6000),
               'kind':args.get('kind','task'),'priority':args.get('priority',''),'status':args.get('column') or 'todo',
               'cases':args.get('cases') or [],'owner':w.clean(args.get('owner',''),80)}}
    elif action=='card.move':
        card_id=w._required(args,'card',100)
        task=next((item for item in tasks.read().get('tasks',[]) if item.get('id')==card_id),None)
        if not task: raise ValueError('No such board card')
        column=args.get('column')
        if column not in tasks.COLUMNS: raise ValueError('Unknown board column')
        shown={'action':action,'title':'Move '+task['id'],'card':task['id'],'from':task.get('status'),'to':column}
    else:
        status=str(args.get('status','')).upper()
        if status not in {'PASS','FAIL','BLOCKED'}: raise ValueError('Verdict must be PASS, FAIL, or BLOCKED')
        case_id=w._required(args,'case',100)
        known={item['id']:item for item in build.read()['cases']}
        if case_id not in known: raise ValueError('Unknown QA case')
        shown={'action':action,'title':'Record '+status,'case':case_id,'status':status,
               'run':args.get('run') or 'current','environment':args.get('environment') or 'Unspecified',
               'note':w.clean(args.get('note',''),3000)}
    digest=hashlib.sha256(json.dumps([shown,w.identity()],sort_keys=True).encode()).hexdigest()
    return {**shown,'digest':digest,'restore_notice':RESTORE_LIMITS}


def dock_execute(action,args,digest,actor='user'):
    """Run one reviewed dock mutation. There is deliberately no write mode."""
    if actor!='user': raise ValueError('Only the person in the console can approve a dock action')
    review=dock_preview(action,args)
    if digest!=review['digest']: raise ValueError('Action changed since review; review it again')
    point=create_restore_point(actor='assistant')
    if action=='script.run':
        script=runner.find_script(args.get('script'))
        approval=None
        described=policy.describe(script,args.get('options'))
        if described['requires_approval']:
            approval=policy.approve(script,args.get('options'),described['digest'],actor)['approval']
        run,note=runner.start_script(args.get('script'),args.get('options'),approval=approval,
                                     idempotency_key=args.get('idempotency_key'))
        if not run: raise ValueError(note)
        result={'run':run.meta(),'note':note}
    elif action=='card.create':
        result=tasks.create(w._required(args,'title',300),status=args.get('column') or 'todo',
                            notes=w.clean(args.get('notes',''),6000),owner=w.clean(args.get('owner',''),80),
                            priority=args.get('priority',''),kind=args.get('kind','task'),
                            cases=args.get('cases') or [],by='assistant')
    elif action=='card.move':
        fields={'status':args.get('column')}
        if args.get('notes') is not None: fields['notes']=w.clean(args.get('notes'),6000)
        result=tasks.update(w._required(args,'card',100),by='assistant',**fields)
    else:
        case_id=w._required(args,'case',100); known={item['id']:item for item in build.read()['cases']}
        run_id=args.get('run') or 'current'
        if not store.read(run_id): store.create(run_id,run_id.title())
        result=store.record(run_id,case_id,args.get('environment') or 'Unspecified',
                            str(args.get('status','')).upper(),w.clean(args.get('note',''),3000),'assistant',
                            known[case_id].get('fingerprint',''))
    return {'result':w.redact(result),'restore_point':w.redact(point)}


def state():
    with w.database() as conn:
        workflows=w.rows(conn,'workflow')[-30:]
    for item in workflows:
        if item.get('owner') != os.getpid() and item.get('status') in {'running','starting'}:
            item['status']='disconnected'
            item['note']='Previous workflow owner is unavailable. Inspect durable run IDs before restarting.'
    projects=project_registry.projects(project.ROOT)['projects']
    return {'identity':w.identity(),'restore_points':restore_points_state(),'workflows':workflows,'projects':projects}


def read(section,args=None):
    args=args or {}
    if section=='state': return state()
    if section=='restore-point.preview':
        with w.database() as conn: saved=w.get(conn,'restore_point',w._required(args,'id',200))
        if not saved: raise ValueError('Restore point not found')
        root=_git_root();current=_snapshot_tree(root);changes=_tree_changes(root,saved['tree'],current)
        digest=hashlib.sha256(json.dumps([saved['id'],saved['tree'],current,w.identity()],sort_keys=True).encode()).hexdigest()
        return {'restore_point_id':saved['id'],'changes':changes,'digest':digest,'limits':RESTORE_LIMITS,
                'summary':f'{len(changes)} project file'+('' if len(changes)==1 else 's')+' will be put back.'}
    if section=='projects': return project_registry.projects(project.ROOT)
    if section=='project.status': return project_registry.status(w._required(args,'id',200))
    if section=='project.preview':
        view=project_registry.preview(w._required(args,'root',2000),args.get('name'))
        view.update(initialization_path=str(Path(view['root'])/'.console')+'/',
                    initialization_writes=['config.json','scripts/scripts.json','board/meta.json','board/cards/','qa/','var/'],
                    switch_behavior='Services owned by this console keep running. Services, tasks, QA, docs, and settings in the destination belong to that project.')
        view['digest']=hashlib.sha256(json.dumps(view,sort_keys=True).encode()).hexdigest()
        return view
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
    if action=='restore-point.create':
        return create_restore_point(actor,conn)
    if action=='restore-point.restore':
        saved=w.get(conn,'restore_point',w._required(args,'id',200))
        if not saved: raise ValueError('Restore point not found')
        root=_git_root();current=_snapshot_tree(root)
        digest=hashlib.sha256(json.dumps([saved['id'],saved['tree'],current,w.identity()],sort_keys=True).encode()).hexdigest()
        if args.get('digest')!=digest: raise ValueError('Project files changed after the restore preview; review them again')
        changes=_tree_changes(root,saved['tree'],current);recovery=uuid.uuid4().hex
        _git(root,'update-ref',f'{RECOVERY_REF}/{recovery}',current)
        fd,index=tempfile.mkstemp(prefix='caddie-restore-index-');os.close(fd);os.unlink(index)
        env={**os.environ,'GIT_INDEX_FILE':index,'GIT_WORK_TREE':str(root)}
        try:
            _git(root,'read-tree',current,env=env)
            _git(root,'read-tree','--reset','-u',saved['tree'],env=env)
        except ValueError as exc:
            raise ValueError(f'Restore stopped. The pre-restore state is retained at {RECOVERY_REF}/{recovery}: {exc}') from exc
        finally:
            if os.path.exists(index): os.unlink(index)
        return {'id':saved['id'],'restored':[item['path'] for item in changes],
                'recovery_ref':f'{RECOVERY_REF}/{recovery}','ignored_files_preserved':True}
    if action=='project.open':
        view=read('project.preview',args)
        if args.get('digest')!=view['digest']: raise ValueError('The project folder changed after review; review it again')
        return project_registry.open_project(view['root'],view['name'],args.get('initialize') is True)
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
