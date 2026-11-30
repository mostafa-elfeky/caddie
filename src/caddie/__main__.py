"""Start a Caddie program.

    python3 <checkout>/src/caddie <program> [args]    # what ./console and Caddie use
    python3 -m caddie <program> [args]                # with src/ on PYTHONPATH, or installed
    caddie <program> [args]                           # the installed entry point

<program> is one of PROGRAMS: the module PROGRAMS maps it to runs as ``__main__``,
exactly as ``python3 -m caddie.<subpackage>.<program>`` would. The program names are
the bare module names; PROGRAMS holds the dotted path each one lives at.

./console, the project registry (hub and project workers) and the MCP adapter
registration all use the first form. The absolute package path is then part of
every process's command line, which is how ./update-local and the registry tell
this checkout's processes from another Caddie's; and nothing depends on the
working directory or PYTHONPATH. This file is the one launcher shim: started as a
folder, Python puts the package folder itself on sys.path, so it is replaced by
its parent (src/) before any module is imported.
"""
import os
import runpy
import sys

PROGRAMS = {'hub': 'caddie.serving.hub',
            'serve': 'caddie.serving.serve',
            'mcp_server': 'caddie.clients.mcp_server',
            'project_registry': 'caddie.projects.project_registry',
            'project_setup': 'caddie.projects.project_setup',
            'bootstrap': 'caddie.projects.bootstrap',
            'cli_client': 'caddie.clients.cli_client',
            'record': 'caddie.qa.record',
            'task': 'caddie.work.task',
            'public_package': 'caddie.reference.public_package',
            'export_review': 'caddie.qa.export_review',
            'migrate': 'caddie.core.migrate',
            'health': 'caddie.projects.health'}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in PROGRAMS:
        print('usage: caddie <program> [args]\nprograms: ' + ', '.join(PROGRAMS), file=sys.stderr)
        return 2
    sys.argv = argv
    runpy.run_module(PROGRAMS[argv[0]], run_name='__main__', alter_sys=True)
    return 0


if __name__ == '__main__':
    if not __package__:
        _here = os.path.dirname(os.path.abspath(__file__))
        sys.path[:] = [entry for entry in sys.path if os.path.abspath(entry or os.curdir) != _here]
        sys.path.insert(0, os.path.dirname(_here))
    sys.exit(main())
