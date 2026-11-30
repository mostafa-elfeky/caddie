"""Authenticated CLI access to the shared local console API."""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from ..projects import bootstrap
from ..core import policy
from ..core import project
from ..projects import project_registry


def request(path, data=None):
    ident=bootstrap.identity(project.ROOT)
    headers={'Content-Type':'application/json','X-Console-Token':policy.token('browser'),
             'X-Console-Project':ident['project_id'],'X-Console-Checkout':ident['checkout_id']}
    url=os.environ.get('CONSOLE_URL','http://localhost:'+os.environ.get('CONSOLE_PORT','7777'))
    url=project_registry.server_url(project.ROOT,url)
    req=urllib.request.Request(url+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
    with urllib.request.urlopen(req,timeout=30) as response: return json.load(response)


def _same_checkout(preview_identity):
    ident=bootstrap.identity(project.ROOT)
    if any(preview_identity[k]!=ident[k] for k in ('project_id','checkout_id')): raise ValueError('The selected console belongs to a different checkout')
    return ident


def remove_scripts(argv):
    """console scripts rm <id> [<id>...] [--yes]: list, ask, then remove through the console.
    Scripts go by id only; a group goes when its last script does."""
    parser=argparse.ArgumentParser(prog='console scripts rm',description='Take scripts off the Run page. The files they run are not deleted.')
    parser.add_argument('ids',nargs='*',metavar='id');parser.add_argument('--yes',action='store_true',help='do not ask')
    args=parser.parse_args(argv)
    if not args.ids: parser.error('Name the script id(s) to remove')
    from urllib.parse import urlencode
    preview=request('/api/v1/project/scripts.remove?'+urlencode({'ids':','.join(args.ids)}))
    ident=_same_checkout(preview['identity'])
    scripts=preview['scripts']
    for item in scripts:
        marks=(['running — stop it first'] if item.get('running') else [])+(['schedule stops'] if item.get('automatic_on') else [])
        print('  %-22s %-28s %s%s'%(item['id'],item.get('env','')+'/'+item.get('group',''),item.get('name',''),('  ['+'; '.join(marks)+']') if marks else ''))
    print('The files they run are not deleted.')
    if preview['running']: raise ValueError('Stop %s first, then remove.'%', '.join(preview['running']))
    if not args.yes:
        if not sys.stdin.isatty(): raise ValueError('Removing scripts needs a yes: run it in a terminal, or pass --yes.')
        try: answer=input('Remove these %d script(s)? [y/N] '%len(scripts))
        except (EOFError,KeyboardInterrupt): answer=''; print()
        if answer.strip().lower()!='y': print('Nothing removed.');return 1
    result=request('/api/v1/project/scripts.remove',{**ident,'ids':[item['id'] for item in scripts],'digest':preview['digest']})
    print('Removed: '+', '.join(result['removed'])+('. Schedules stopped: '+', '.join(result['schedules_stopped']) if result.get('schedules_stopped') else '')+'.')
    return 0


def _errors(action):
    try: return action()
    except urllib.error.HTTPError as exc:
        try: message=json.load(exc).get('error',str(exc))
        except ValueError: message=str(exc)
    except (OSError,ValueError) as exc:
        message=str(exc)
    sys.stdout.flush()   # what was listed comes before the refusal
    print(message,file=sys.stderr);return 1


def main(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    if argv[:1]==['scripts-rm']: return _errors(lambda: remove_scripts(argv[1:]))
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['run']);parser.add_argument('script');args=parser.parse_args(argv)
    try:
        from urllib.parse import urlencode
        preview=request('/api/v1/project/action?'+urlencode({'script':args.script}))
        ident=bootstrap.identity(project.ROOT)
        if any(preview['identity'][k]!=ident[k] for k in ('project_id','checkout_id')): raise ValueError('The selected console belongs to a different checkout')
        approval=None
        if preview['requires_approval']:
            print(json.dumps(preview,ensure_ascii=False,indent=2))
            if not sys.stdin.isatty(): raise ValueError('User approval required. Review and run this action in the console browser.')
            if input('Approve this exact action? [y/N] ').strip().lower()!='y': return 1
            approval=request('/api/v1/project/action.approve',{**ident,'script':args.script,'digest':preview['digest']})['approval']
        result=request('/api/v1/project/action.run',{**ident,'script':args.script,'approval':approval,'idempotency_key':str(uuid.uuid4())})
        print(json.dumps(result,ensure_ascii=False));return 0
    except urllib.error.HTTPError as exc:
        try: message=json.load(exc).get('error',str(exc))
        except ValueError: message=str(exc)
        print(message,file=sys.stderr);return 1
    except (OSError,ValueError) as exc:
        print(str(exc),file=sys.stderr);return 1

if __name__=='__main__': sys.exit(main())
