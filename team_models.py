"""Model suggestions for role preferences; no model probe or session launch."""
import json
import os
from pathlib import Path

EFFORTS = ['low','medium','high','xhigh','max','ultra']


def catalog():
    # Prefer this machine's public picker metadata; never return cache identity or credentials.
    models = []
    path = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'models_cache.json'
    try:
        with path.open() as stream: cached = json.load(stream)
        entries = cached.get('models',[]) if isinstance(cached,dict) else []
        for model in entries[:100]:
            if not isinstance(model,dict) or model.get('visibility') != 'list': continue
            key = model.get('slug')
            if not isinstance(key,str) or not key or len(key)>160: continue
            levels = model.get('supported_reasoning_levels',[])
            efforts = [e['effort'] for e in levels if isinstance(e,dict) and e.get('effort') in EFFORTS]
            label = model.get('display_name') or key
            models.append({'id':key,'label':label if isinstance(label,str) else key,'client':'codex','efforts':efforts})
    except (OSError,ValueError,TypeError):
        models = []
    if not models:
        models = [{'id':'gpt-6-'+name, 'label':name.title()+' · GPT-6', 'client':'codex',
                   'efforts':EFFORTS if name != 'luna' else EFFORTS[:-1]} for name in ('astra','sol','luna')]
    for model in models:
        parts = model['id'].split('-')
        if parts[-1] in {'astra','sol','luna','terra'}:
            model['label'] = parts[-1].title() + ' · ' + '-'.join(parts[:-1]).upper()
    models += [{'id':name,'label':name.title(),'client':'claude',
                'efforts':EFFORTS[:-1] if name != 'haiku' else []} for name in ('sonnet','opus','haiku')]
    return models


def validate(role, previous, client, options):
    model = role.get('model', previous.get('model',''))
    effort = role.get('effort', previous.get('effort',''))
    if not isinstance(model,str) or len(model)>160 or any(ord(c)<32 for c in model):
        raise ValueError('Model must be a model ID of at most 160 characters')
    model = model.strip()
    if not isinstance(effort,str) or effort not in ['',*EFFORTS]:
        raise ValueError('Choose a listed effort level or Model default')
    known = next((item for item in options if item['id']==model),None)
    if known:
        if client != known['client']: raise ValueError('Choose the matching client for this model')
        if effort and effort not in known['efforts']: raise ValueError('This model does not list that effort level; choose Model default or a listed level')
    return {'model':model,'effort':effort}
