"""Source architecture fallback when a project has no declared service map."""
from pathlib import Path

from . import CHECKOUT

# Caddie's own files, relative to its checkout.
PACKAGE = 'src/caddie/'
WEB = PACKAGE + 'web/'


def build(root, groups):
    root = Path(root).resolve()
    def node(key, name, tier, description, files):
        return {'id':key, 'name':name, 'tier':tier, 'kind':'component',
                'description':description, 'note':'Source: ' + ', '.join(files),
                'source_files':files, 'presentation':{'state':'unchecked','label':'Source component'}}
    if CHECKOUT is not None and root == CHECKOUT:
        nodes = [
            node('browser','Browser UI','Interface','Project pages and browser requests.', [WEB+'home.html',PACKAGE+'nav.py',WEB+'project-routing.js']),
            node('hub','Project hub','Routing','One public HTTP server on port 7777; routes requests to the selected project.', [PACKAGE+'hub.py',PACKAGE+'project_transport.py']),
            node('registry','Project registry','Routing','Saved project names and paths; starts isolated project workers.', [PACKAGE+'project_registry.py']),
            node('worker','Project worker','Project','Serves pages and APIs for one project over a private Unix socket.', [PACKAGE+'serve.py',PACKAGE+'project.py']),
            node('workflows','Project workflows','Work','Tasks, architecture, QA and team configuration.', [PACKAGE+'console_app.py',PACKAGE+'workspace.py',PACKAGE+'tasks.py',PACKAGE+'advisor.py',PACKAGE+'team.py']),
            node('agents','AI clients','Work','Runs the selected Codex or Claude CLI when an AI action is requested.', [PACKAGE+'agent.py',PACKAGE+'project_references.py']),
            node('data','Project data','Storage','Workspace SQLite, task files, configuration and runs inside the project’s .console folder.', [PACKAGE+'workspace.py',PACKAGE+'tasks.py',PACKAGE+'project.py']),
        ]
        edges = [('browser','hub','HTTP'),('hub','registry','lookup'),('hub','worker','Unix socket'),
                 ('worker','workflows','API'),('workflows','agents','AI request'),('workflows','data','read / write')]
        summary = 'Caddie components and request flow. Open a node for its source files. This source map does not report service health.'
        tiers = ['Interface','Routing','Project','Work','Storage']
    elif groups:
        nodes = [node('project',root.name,'Project','Source groups found in this project. Lines indicate containment, not runtime dependencies.', [])]
        for index, group in enumerate(groups):
            nodes.append(node('source-'+str(index),group['name'],'Source',
                              str(group['count'])+' files detected. Representative files are listed below.',group['files']))
        edges = [('project',n['id'],'contains') for n in nodes[1:]]
        tiers = ['Project','Source']
        summary = 'Detected source structure. Lines show containment; runtime connections require a declared service map.'
    else:
        return None
    return {'mode':'source', 'tiers':tiers, 'nodes':nodes, 'groups':[],
            'edges':[{'from':a,'to':b,'label':label} for a,b,label in edges], 'summary':summary}
