# Caddie

## Purpose
Caddie is a local helper for building software in Codex or Claude Code. Coding
conversations and execution stay in those clients; Caddie supports them with
project context, team settings, tasks, architecture, QA, and documentation.
The user supplies each project's name and folder path. Caddie creates `.console/`
in that folder and scopes services, tasks, QA, docs, settings, and runtime records
to that project. Caddie itself is not tied to a particular repository.

## Platform
Web interface served on localhost, using the existing Python standard-library
server and HTML/CSS/JavaScript pages. One public port (7777) serves all projects;
project paths isolate navigation and requests. Existing project data must be preserved.

## Workflow
Start with the saved project list. Add a name and existing folder path, then open
a project. Switch projects without mixing their records or running actions.

## Established implementation
The interface uses the existing dark navigation, system fonts, and restrained
violet controls. This feature extends that interface without redesigning it.
