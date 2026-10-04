"""Role-bound launch contracts and evidence gates for explicitly managed tasks."""
import hashlib
import json
import secrets
import time
from pathlib import Path
from . import workspace as w
from . import team
from . import team_models

ROLE_KIND = {'qaid':'observer', 'sanad_senior':'builder', 'sanad_junior':'builder',
             'raqeeb_senior':'reviewer', 'raqeeb_junior':'reviewer', 'katib':'builder'}
STEPS = ('brief', 'implementation', 'documentation', 'verification')


def katib_enabled(conn=None):
    """With Katib off there is no separate documentation step; Sanad covers it.
    Inside a transaction, pass its connection so the read does not wait on it."""
    saved = (w.get(conn,'team','project') or {'roles':team.DEFAULT_ROLES}) if conn else team.state()
    return next(role for role in saved['roles'] if role['id'] == 'katib').get('enabled', True)


def running_team_sessions():
    """Team-role launches still running in this project's worker. Call with runner.RUNS_LOCK held."""
    from . import runner
    return [run for run in runner.RUNS.values() if getattr(run, 'team_config', None) and not run.done]


# One token per launch call that passed the limit and is still starting; guarded by runner.RUNS_LOCK.
_RESERVED = set()


def gate_parallel(saved):
    """Refuse a team launch that would exceed the team's parallel limit. Call with runner.RUNS_LOCK
    held, passing a team already read, so no database read happens under the lock."""
    limit = saved.get('max_parallel', team.DEFAULT_MAX_PARALLEL)
    running = len(running_team_sessions()) + len(_RESERVED)
    if running >= limit:
        raise ValueError(f'{running} team {"session is" if running == 1 else "sessions are"} already running and the team allows '
                         f'{limit} at once. Wait for one to finish or raise the parallel limit in Team.')


def reserve_slot():
    """Hold one parallel slot for a launch before anything about it is written, so a
    refused launch leaves no records. Returns a token unique to this call; release
    exactly that token once the run is registered or the start failed, so a second
    start of the same plan can never free the first one's slot."""
    from . import runner
    import uuid
    saved = team.state()  # read before the lock; stop and poll also take RUNS_LOCK
    token = uuid.uuid4().hex
    with runner.RUNS_LOCK:
        gate_parallel(saved)
        _RESERVED.add(token)
    return token


def release_slot(token):
    """Call with runner.RUNS_LOCK held."""
    _RESERVED.discard(token)


def resolve(args):
    role_id = args.get('team_role')
    if role_id not in ROLE_KIND:
        raise ValueError('Choose one of the six project team roles')
    saved = team.state()
    role = next(r for r in saved['roles'] if r['id'] == role_id)
    if not role.get('enabled', True):
        raise ValueError(role['name']+' · '+role['level']+' is switched off in Team; switch it on or choose another role')
    from . import runner
    with runner.RUNS_LOCK: gate_parallel(saved)
    client = role['agent'] if role['agent'] != 'any' else args.get('client', 'codex')
    if client not in ('codex', 'claude'):
        raise ValueError('This role uses an unsupported client; configure Codex or Claude in Team before launching')
    model = role.get('model') or args.get('model', '')
    effort = role.get('effort') or args.get('effort', '')
    if role.get('model') and args.get('model') and args['model'] != model:
        raise ValueError('Model conflicts with the saved team role')
    if role.get('effort') and args.get('effort') and args['effort'] != effort:
        raise ValueError('Effort conflicts with the saved team role')
    team_models.validate({'model':model,'effort':effort},{},client,team_models.catalog())
    if client=='claude' and effort and effort not in ('low','medium','high','xhigh','max'):
        raise ValueError('This Claude adapter does not support that effort level')
    if args.get('resume_session'):
        raise ValueError('Team roles start fresh sessions so implementation and review remain separate')
    return {'team_role':role_id,'name':role['name'],'level':role['level'],
            'responsibility':role['responsibility'],'team_revision':saved['revision'],
            'client':client,'model':model,'effort':effort,'role':ROLE_KIND[role_id]}


def gate_launch(task_id, contract):
    state = read(task_id)
    role = contract['team_role']
    if role != 'qaid' and state.get('brief') and state['brief'].get('task_fingerprint')!=task_fingerprint(w.task(task_id)):
        raise ValueError('Task brief changed; launch Qaid again')
    if role != 'qaid' and not state.get('brief'):
        raise ValueError('Launch Qaid first to record the brief for this task card')
    if role in ('katib','raqeeb_senior','raqeeb_junior') and not state.get('implementation'):
        raise ValueError('Sanad must record implementation before documentation or verification')
    if role == 'katib' and not katib_enabled():
        raise ValueError('Katib is switched off in Team; Sanad updates documentation during implementation')
    if role.startswith('raqeeb') and state['implementation'].get('contracts_changed') and not state.get('documentation') and katib_enabled():
        raise ValueError('Katib must record changed documentation before the final verification')
    prerequisites=[] if role=='qaid' else ['brief']
    if role=='katib' or role.startswith('raqeeb'): prerequisites.append('implementation')
    if role.startswith('raqeeb') and state.get('documentation'): prerequisites.append('documentation')
    for step in prerequisites:
        if run_meta(state[step]['run_id']).get('status')!='ok':
            raise ValueError(step.capitalize()+' session must finish successfully before handoff')


def bind_run(conn, run, contract):
    token = secrets.token_urlsafe(32)
    run.env_extra['CADDIE_LAUNCH_TOKEN'] = token
    run.team_config = {'requested':contract, 'observed':{}, 'status':'unverified',
                       'note':'Flags set at launch; runtime model and effort have not been reported.'}
    w.put(conn,'team_launch',run.id,{'task_id':run.task_id,'requested':contract,
          'token_hash':hashlib.sha256(token.encode()).hexdigest(),'expires_at':time.time()+600})
    if not w.get(conn,'team_workflow',run.task_id):
        w.put(conn,'team_workflow',run.task_id,{'task_id':run.task_id,'managed':True})


def bind_session(conn, args, client, role):
    launch = w.get(conn,'team_launch',args.get('run_id',''))
    if not launch:
        if args.get('launch_token'): raise ValueError('Unknown team launch')
        return {}
    supplied = hashlib.sha256(args.get('launch_token','').encode()).hexdigest()
    if not secrets.compare_digest(launch['token_hash'],supplied) or launch['expires_at'] < time.time():
        raise ValueError('Team launch credentials are missing or expired')
    if launch.get('registered'): raise ValueError('This team launch already registered a session')
    expected = launch['requested']
    if client != ('claude-code' if expected['client']=='claude' else 'codex') or role != expected['role']:
        raise ValueError('Session client or role differs from the reviewed launch')
    w.put(conn,'team_launch',launch['id'],{**launch,'registered':True})
    return {'team_role':expected['team_role'],'task_id':launch['task_id'],
            'requested_config':expected,'role_provenance':'launch_bound'}


def observed(run, line):
    if not getattr(run,'team_config',None) or run.team_config['status']=='mismatch': return
    try: event = json.loads(line)
    except (ValueError, TypeError): return
    if not isinstance(event,dict): return
    # Only documented runtime envelopes count. Assistant text is never confirmation.
    if run.team_config['requested']['client'] != 'claude' or event.get('type')!='system' or event.get('subtype')!='init': return
    model = event.get('model')
    if not isinstance(model,str) or not model: return
    run.team_config['observed']['model'] = model[:200]
    wanted = run.team_config['requested'].get('model','')
    matches = not wanted or wanted == model or (wanted in ('sonnet','opus','haiku') and model.startswith('claude-'+wanted+'-'))
    if not matches:
        run.team_config.update(status='mismatch', note='Runtime model differs from the reviewed model; run stopped.')
        run.assistant_error = run.team_config['note']
        if run.proc and run.proc.poll() is None:
            import os, signal
            try: os.killpg(run.proc.pid, signal.SIGTERM)
            except ProcessLookupError: pass
            def ensure_stopped():
                deadline=time.time()+5
                while time.time()<deadline and run._group_alive(run.proc.pid): time.sleep(.1)
                if run._group_alive(run.proc.pid):
                    try: os.killpg(run.proc.pid,signal.SIGKILL)
                    except ProcessLookupError: pass
            import threading
            threading.Thread(target=ensure_stopped,daemon=True).start()
    elif run.team_config['status'] != 'mismatch':
        run.team_config.update(status='partially_observed',note='Model reported by CLI; runtime effort remains unverified.')


def read(task_id):
    w.task(task_id)
    with w.database() as conn:
        state = w.get(conn,'team_workflow',task_id) or {'task_id':task_id,'managed':False,'revision':0}
    with w.database() as conn:
        launches=[row for row in w.rows(conn,'team_launch') if row['task_id']==task_id][-20:]
    state['runs']=[{'id':row['id'],'role':row['requested']['name']+' · '+row['requested']['level'],
                    'status':run_meta(row['id']).get('status','unavailable'),
                    'config':run_meta(row['id']).get('team_config') or {'requested':row['requested'],'observed':{},'status':'unverified','note':'Runtime metadata unavailable.'}} for row in launches]
    state['katib_enabled'] = katib_enabled()
    if state.get('managed'):
        state['blockers'] = blockers(state)
        state['ready'] = not state['blockers']
    else:
        state.update(blockers=['Start with Qaid to enable the team workflow for this task.'], ready=False)
    return state


def run_meta(run_id):
    from . import runner
    run = runner.RUNS.get(run_id)
    if run: return run.meta()
    if not __import__('re').fullmatch(r'[A-Za-z0-9_-]+',run_id): return {}
    try: return json.loads((Path(w.project.RUN_LOGS)/run_id/'meta.json').read_text())
    except (OSError,ValueError): return {}


def task_fingerprint(task):
    return hashlib.sha256(json.dumps({key:task.get(key,'') for key in ('title','notes')},sort_keys=True).encode()).hexdigest()


def blockers(state):
    missing = []
    for key in ('brief','implementation','verification'):
        if not state.get(key): missing.append(key+' required')
    brief=state.get('brief')
    if brief and brief.get('task_fingerprint')!=task_fingerprint(w.task(state['task_id'])):
        missing.append('task brief changed; Qaid must record the updated brief')
    for step in STEPS:
        entry=state.get(step)
        if entry:
            meta=run_meta(entry['run_id'])
            if meta.get('status')!='ok': missing.append(step+' session must finish successfully')
            if (meta.get('team_config') or {}).get('status')=='mismatch': missing.append(step+' configuration mismatch')
    implementation = state.get('implementation',{})
    if implementation.get('contracts_changed') and not state.get('documentation') and katib_enabled():
        missing.append('documentation required because a contract changed')
    verification = state.get('verification')
    if verification:
        if verification.get('outcome') != 'pass': missing.append('verification has not passed')
        if not w.same_snapshot(verification.get('snapshot'),w.snapshot()): missing.append('verification is stale; check the current files again')
    return missing


def guard_done(task_id, fields=None):
    with w.database() as conn: state = w.get(conn,'team_workflow',task_id)
    if state:
        missing = blockers(state)
        if fields and state.get('brief') and task_fingerprint({**w.task(task_id),**{k:v for k,v in fields.items() if v is not None}})!=state['brief'].get('task_fingerprint'):
            missing.append('task brief changed; Qaid must record the updated brief')
        if missing: raise ValueError('Team workflow: '+ '; '.join(missing))


def record(conn, args):
    session = w._session(conn,args)
    w._claim(conn,args)
    task_id = w._required(args,'task_id',200)
    state = w.get(conn,'team_workflow',task_id)
    if not state or session.get('role_provenance')!='launch_bound' or session.get('task_id')!=task_id:
        raise ValueError('Checkpoints require a team session launched for this task')
    if args.get('expected_revision') != state['revision']: raise ValueError('Stale revision; reload workspace/workflow')
    from . import runner
    run = runner.RUNS.get(session.get('run_id'))
    if not run or run.done or not run.team_config or run.team_config['status']=='mismatch':
        raise ValueError('Checkpoint needs an active launch without a configuration mismatch')
    step = args.get('step')
    role = session.get('team_role','')
    permitted = {'qaid':('brief',), 'katib':('documentation',)}.get(role,
                ('implementation',) if role.startswith('sanad_') else ('verification',))
    if step not in permitted: raise ValueError('This checkpoint belongs to a different team role')
    entry = {'summary':w._required(args,'summary',4000),'session_id':session['id'],
             'run_id':run.id,'team_role':role,'provenance':'agent_report','at':time.time(),
             'configuration':run.team_config.copy()}
    if step == 'brief':
        entry['task_fingerprint']=task_fingerprint(w.task(task_id))
        for key in STEPS: state.pop(key,None)
    else:
        if not state.get('brief'): raise ValueError('Qaid must record the brief first')
        if step == 'implementation':
            if type(args.get('contracts_changed')) is not bool: raise ValueError('State whether documented contracts changed')
            entry['contracts_changed'] = args['contracts_changed']
            state.pop('verification',None); state.pop('documentation',None)
        else:
            implementation = state.get('implementation')
            if not implementation: raise ValueError('Sanad must record implementation first')
            if step == 'documentation': state.pop('verification',None)
            if step == 'verification':
                if implementation['contracts_changed'] and not state.get('documentation') and katib_enabled(conn): raise ValueError('Katib must record documentation first')
                if session['id']==implementation['session_id'] or run.id==implementation['run_id']: raise ValueError('Verification must use a separate session')
                if args.get('outcome') not in ('pass','fail'): raise ValueError('Verification needs pass or fail')
                entry.update(outcome=args['outcome'], evidence=w._required(args,'evidence',4000),snapshot=w.snapshot())
                if not entry['snapshot']['complete']: raise ValueError('Source snapshot is incomplete; verification cannot certify this scope')
    state[step] = entry
    run.team_config.setdefault('checkpoints',{})[step]={key:value for key,value in entry.items() if key not in ('snapshot','configuration')}
    run._persist_meta()
    return w.put(conn,'team_workflow',task_id,state,expected=args['expected_revision'])
