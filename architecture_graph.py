"""Source architecture fallback when a project has no declared service map."""
from pathlib import Path


def build(root, groups):
    root = Path(root).resolve()
    def node(key, name, tier, description, files):
        return {'id':key, 'name':name, 'tier':tier, 'kind':'component',
                'description':description, 'note':'Source: ' + ', '.join(files),
                'source_files':files, 'presentation':{'state':'unchecked','label':'Source component'}}
    if root == Path(__file__).resolve().parent:
        nodes = [
            node('browser','Browser UI','Interface','Project pages and browser requests.', ['home.html','nav.py','project-routing.js']),
            node('hub','Project hub','Routing','One public HTTP server on port 7777; routes requests to the selected project.', ['hub.py','project_transport.py']),
            node('registry','Project registry','Routing','Saved project names and paths; starts isolated project workers.', ['project_registry.py']),
            node('worker','Project worker','Project','Serves pages and APIs for one project over a private Unix socket.', ['serve.py','project.py']),
            node('workflows','Project workflows','Work','Tasks, architecture, QA and team configuration.', ['console_app.py','workspace.py','tasks.py','advisor.py','team.py']),
            node('agents','AI clients','Work','Runs the selected Codex or Claude CLI when an AI action is requested.', ['agent.py','project_references.py']),
            node('data','Project data','Storage','Workspace SQLite, task files, configuration and runs inside the project’s .console folder.', ['workspace.py','tasks.py','project.py']),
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
