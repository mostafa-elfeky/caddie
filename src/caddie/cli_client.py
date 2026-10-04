"""Authenticated CLI access to the shared local console API."""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from . import bootstrap
from . import policy
from . import project
from . import project_registry


def request(path, data=None):
    ident=bootstrap.identity(project.ROOT)
    headers={'Content-Type':'application/json','X-Console-Token':policy.token('browser'),
             'X-Console-Project':ident['project_id'],'X-Console-Checkout':ident['checkout_id']}
    url=os.environ.get('CONSOLE_URL','http://localhost:'+os.environ.get('CONSOLE_PORT','7777'))
    url=project_registry.server_url(project.ROOT,url)
    req=urllib.request.Request(url+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
    with urllib.request.urlopen(req,timeout=30) as response: return json.load(response)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['run']);parser.add_argument('script');args=parser.parse_args()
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
