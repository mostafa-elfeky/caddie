"""Project team roles, independent of the client used for an agent session."""
import copy
from ..work import workspace as w
from . import team_models

DEFAULT_ROLES = [
    {'id':'qaid', 'name':'Qaid', 'level':'Lead', 'responsibility':'Start every conversation here. Write the brief and create the task card.', 'agent':'any', 'custom_agent':'', 'model':'', 'effort':'', 'enabled':True},
    {'id':'sanad_senior', 'name':'Sanad', 'level':'Senior', 'responsibility':'Build the change from the brief.', 'agent':'any', 'custom_agent':'', 'model':'', 'effort':'', 'enabled':True},
    {'id':'raqeeb_senior', 'name':'Raqeeb', 'level':'Senior', 'responsibility':'Independently verify the change and report the evidence.', 'agent':'any', 'custom_agent':'', 'model':'', 'effort':'', 'enabled':True},
    {'id':'katib', 'name':'Katib', 'level':'Documentation', 'responsibility':'Update the docs when a documented contract changes.', 'agent':'any', 'custom_agent':'', 'model':'', 'effort':'', 'enabled':True},
    {'id':'sanad_junior', 'name':'Sanad', 'level':'Junior', 'responsibility':'Build the change from the brief.', 'agent':'any', 'custom_agent':'', 'model':'', 'effort':'', 'enabled':True},
    {'id':'raqeeb_junior', 'name':'Raqeeb', 'level':'Junior', 'responsibility':'Independently verify the change and report the evidence.', 'agent':'any', 'custom_agent':'', 'model':'', 'effort':'', 'enabled':True},
]
DEFAULT_MAX_PARALLEL = 2
MAX_PARALLEL_RANGE = (1, 10)
# Qaid leads every task; at least one builder and one reviewer must stay on.
CORE_GROUPS = (('sanad_senior','sanad_junior','Keep at least one Sanad switched on to build changes'),
               ('raqeeb_senior','raqeeb_junior','Keep at least one Raqeeb switched on to verify changes'))


def state(include_options=False):
    with w.database() as conn:
        result = w.get(conn, 'team', 'project') or {
            'id':'project', 'revision':0, **{k:w.identity()[k] for k in ('project_id','checkout_id')},
            'roles':copy.deepcopy(DEFAULT_ROLES)}
    # Records saved before these fields existed read as enabled with the default limit.
    result['roles'] = [{'model':'','effort':'','enabled':True,**role} for role in result['roles']]
    result.setdefault('max_parallel', DEFAULT_MAX_PARALLEL)
    if include_options: result['model_options'] = team_models.catalog()
    return result


def _text(role, key, limit):
    value = role.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError(f'{key.replace("_", " ").capitalize()} must contain 1–{limit} characters')
    return value.strip()


def save(args, actor='user'):
    if actor != 'user':
        raise ValueError('Changing the team requires a user action')
    def update(conn, action, args, actor):
        roles = args.get('roles')
        if not isinstance(roles, list) or len(roles) != len(DEFAULT_ROLES):
            raise ValueError('Include all six team roles')
        ids = [r.get('id') if isinstance(r, dict) else None for r in roles]
        if any(ids.count(default['id']) != 1 for default in DEFAULT_ROLES):
            raise ValueError('Include each team role exactly once')
        if type(args.get('expected_revision')) is not int or args['expected_revision'] < 0:
            raise ValueError('A team revision is required; reload the team')
        previous = w.get(conn,'team','project') or {}
        previous_roles = {role['id']:role for role in previous.get('roles',[])}
        # An older page sends neither field; it keeps what was saved instead of resetting it.
        limit = args.get('max_parallel', previous.get('max_parallel', DEFAULT_MAX_PARALLEL))
        if type(limit) is not int or not MAX_PARALLEL_RANGE[0] <= limit <= MAX_PARALLEL_RANGE[1]:
            raise ValueError('Parallel limit must be a whole number from 1 to 10')
        options = team_models.catalog()
        validated = []
        for default in DEFAULT_ROLES:
            role = next(r for r in roles if r['id'] == default['id'])
            agent = role.get('agent')
            enabled = role.get('enabled', previous_roles.get(role['id'],{}).get('enabled', True))
            if type(enabled) is not bool:
                raise ValueError('Role on/off must be true or false')
            if not isinstance(agent, str) or agent not in {'any','claude','codex','other'}:
                raise ValueError('Choose Any agent, Claude, Codex, or Other')
            validated.append({**default, **team_models.validate(role,previous_roles.get(role['id'],{}),agent,options), 'name':_text(role,'name',80),
                'responsibility':_text(role,'responsibility',600), 'agent':agent,
                'custom_agent':_text(role,'custom_agent',100) if agent == 'other' else '', 'enabled':enabled})
        on = {role['id'] for role in validated if role['enabled']}
        if 'qaid' not in on:
            raise ValueError('Qaid leads every task and cannot be switched off')
        for *ids, message in CORE_GROUPS:
            if not on.intersection(ids): raise ValueError(message)
        return w.put(conn,'team','project',{'roles':validated,'max_parallel':limit},expected=args['expected_revision'])
    result = w.change('team.save',args,actor,update)
    # The record is committed by now; a failed file write must not read as a failed save.
    result['instruction_sync'] = _sync(result)
    result['instructions'] = instructions_status(result)
    return result


def _sync(saved=None, repair=True):
    from . import project_references
    try:
        return {'ok':True, **project_references.sync_team(w.project.ROOT,saved,repair=repair)}
    except Exception as error:
        return {'ok':False, 'error':'TEAM.md was not updated: '+(str(error) or type(error).__name__)}


def instructions_status(saved=None):
    """Compare the project's TEAM.md with the saved team; reading only, never writing."""
    from . import project_references
    try:
        return project_references.team_status(w.project.ROOT,saved or state())
    except Exception as error:
        return {'state':'error', 'path':project_references.TEAM, 'error':str(error) or type(error).__name__}


def current_instructions(saved=None):
    """Bring TEAM.md's marked section up to date when it is missing or stale (for
    example after a pull), then report it. Authored text outside the section stays.
    Malformed markers are reported, never repaired here: only the user's Retry
    (sync_instructions) applies the repair rule. Returns the status and, when a
    write was attempted, its result."""
    saved = saved or state()
    status = instructions_status(saved)
    if status['state'] not in ('missing','stale'): return status, None
    result = _sync(saved, repair=False)
    return instructions_status(saved), result


def sync_instructions(args, actor='user'):
    if actor != 'user':
        raise ValueError('Updating team instructions requires a user action')
    saved = state()  # always the latest saved team, even if the page that asked is older
    result = _sync(saved)
    return {'instruction_sync':result, 'instructions':instructions_status(saved), 'revision':saved['revision']}
