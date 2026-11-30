"""Normalized request/response adapters for the user's authenticated agent CLI.

``stream(prompt, client, session_id=None, write=False)`` returns an iterator of
JSON-ready dictionaries.  The event vocabulary is deliberately client-neutral:

* ``{"type":"text_delta", "text":str}`` — new answer text only.
* ``{"type":"tool_activity", "name":str, "status":"started"|"finished"}``
  — a tool began or ended; optional ``detail`` is short display context.
* ``{"type":"session", "session_id":str}`` — the resumable conversation id.
* ``{"type":"finished", "session_id":str|None, "usage":object|None}`` — the
  call ended successfully.  EOF remains the transport terminator.
* ``{"type":"error", "message":str}`` — the call failed, timed out, or was
  cancelled.  No ``finished`` event follows an error.

The returned iterator has a ``cancel()`` method used by the SSE transport.
``ask(prompt, schema, client, write=False)`` constrains the CLI response with
the supplied JSON Schema, validates the parsed object locally, and returns it.

Calls default to a 300 second timeout. Claude calls also default to a USD 1.00
hard budget. Operators may lower or raise the bounded defaults with
``CADDIE_AGENT_TIMEOUT_SECONDS`` and ``CADDIE_CLAUDE_MAX_BUDGET_USD``. No API
key is accepted or read; credential-shaped environment variables are removed
from the child environment so authentication remains the CLI's responsibility.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time

from ..core import project
from ..work import workspace
import caddie


CLIENTS = {"codex", "claude"}
DOCK_TOOLS = ('ops_state', 'ops_report', 'board_state', 'qa_state', 'logs_search',
              'run_script', 'file_card', 'move_card', 'record_verdict',
              'search_documents', 'open_document')
DEFAULT_TIMEOUT_SECONDS = 300.0
DEFAULT_CLAUDE_BUDGET_USD = 1.0
_SECRET_ENV = re.compile(r"(?:API[_-]?KEY|ACCESS[_-]?TOKEN|AUTHORIZATION|PASSWORD|SECRET)$", re.I)
_PARENT_AGENT_ENV = re.compile(r"^(?:CODEX_(?:CI|SANDBOX|THREAD_ID)|CLAUDECODE|CLAUDE_CODE_)", re.I)


def _number_setting(name, default, low, high):
    try:
        value = float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default
    return value if low <= value <= high else default


def _timeout():
    return _number_setting("CADDIE_AGENT_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS, 1.0, 3600.0)


def _budget():
    return _number_setting("CADDIE_CLAUDE_MAX_BUDGET_USD", DEFAULT_CLAUDE_BUDGET_USD, 0.01, 100.0)


def _environment():
    # The console may itself have inherited credentials. They are not needed:
    # both clients own their authenticated session in their normal local store.
    return {key: value for key, value in os.environ.items()
            if not _SECRET_ENV.search(key) and not _PARENT_AGENT_ENV.search(key)}


def _client(client):
    if client not in CLIENTS:
        raise ValueError("Choose Codex or Claude Code")
    executable = shutil.which(client)
    if not executable:
        raise ValueError(("Codex" if client == "codex" else "Claude Code") +
                         " is not installed; install and authenticate the CLI first")
    return executable


def codex_config_args():
    """Use console-owned settings for every Codex request."""
    return ["--ignore-user-config"]


def _command(client, executable, session_id=None, write=False, schema_path=None, output_path=None,
             model=None, tools=True, dock_call_id=None):
    root = str(Path(project.ROOT).resolve())
    if client == "codex":
        command = [executable, "exec", "-s", "workspace-write" if write else "read-only",
                   "--json", "-C", root, *codex_config_args()]
        if schema_path:
            command += ["--output-schema", schema_path]
        if output_path:
            command += ["--output-last-message", output_path]
        if not tools:
            command += ["--disable", "shell_tool", "--disable", "apps",
                        "--disable", "browser_use", "--disable", "multi_agent"]
        elif dock_call_id:
            entry=_dock_mcp(dock_call_id)
            command += ["--disable", "shell_tool", "--disable", "apps",
                        "--disable", "browser_use", "--disable", "multi_agent",
                        "-c", 'mcp_servers.dock.command='+json.dumps(entry['command']),
                        "-c", 'mcp_servers.dock.args='+json.dumps(entry['args']),
                        "-c", 'mcp_servers.dock.env={'+', '.join(json.dumps(k)+' = '+json.dumps(v) for k,v in entry['env'].items())+'}',
                        "-c", 'mcp_servers.dock.enabled=true',
                        "-c", 'mcp_servers.dock.enabled_tools='+json.dumps(list(DOCK_TOOLS))]
            for name in DOCK_TOOLS:
                command += ["-c", 'mcp_servers.dock.tools.'+name+'.approval_mode="approve"']
        if model:
            command += ["--model", workspace.clean(model, 200)]
        if session_id:
            command += ["resume", session_id, "-"]
        else:
            command += ["-"]
        return command
    command = [executable, "-p", "--verbose", "--max-budget-usd", str(_budget())]
    if model:
        command += ["--model", workspace.clean(model, 200)]
    if schema_path:
        command += ["--output-format", "json", "--json-schema", Path(schema_path).read_text()]
    else:
        command += ["--output-format", "stream-json", "--include-partial-messages"]
    if write:
        command += ["--permission-mode", "acceptEdits"]
    elif dock_call_id:
        command += ["--permission-mode", "bypassPermissions"]
    else:
        command += ["--permission-mode", "plan", "--disallowedTools", "Edit,Write,NotebookEdit"]
    if not tools:
        command += ["--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
    elif dock_call_id:
        entry=_dock_mcp(dock_call_id)
        command += ["--tools",','.join('mcp__dock__'+name for name in DOCK_TOOLS),
                    "--strict-mcp-config","--mcp-config",json.dumps({'mcpServers':{'dock':entry}})]
    if session_id:
        command += ["--resume", session_id]
    return command


def _dock_mcp(call_id):
    adapter=caddie.command('mcp_server')
    return {'command':adapter[0],'args':adapter[1:],
            'env':{'CADDIE_PROJECT':str(Path(project.ROOT).resolve()),
                   'CONSOLE_PORT':os.environ.get('CONSOLE_PORT','7777'),
                   'CADDIE_DOCK_CALL':workspace.clean(call_id,200)}}


def _stop_process(proc):
    if not proc:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (AttributeError, OSError):
        if proc.poll() is None:
            proc.terminate()
    if proc.poll() is not None:
        return
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (AttributeError, OSError):
            proc.kill()


class _Stream:
    def __init__(self, prompt, client, session_id, write, model, dock_call_id=None):
        self.prompt = workspace.clean(prompt, 24000)
        self.client = client
        self.session_id = workspace.clean(session_id, 300) if session_id else None
        self.write = write
        self.model = workspace.clean(model, 200) if model else None
        self.dock_call_id = workspace.clean(dock_call_id, 200) if dock_call_id else None
        self.proc = None
        self.cancelled = threading.Event()

    def cancel(self):
        self.cancelled.set()
        _stop_process(self.proc)

    def __iter__(self):
        return self._events()

    def _events(self):
        started = time.monotonic()
        result_queue = queue.Queue()
        stderr = []
        emitted_text = False
        seen_text = {}
        usage = None
        failure_detail = None
        error_emitted = False
        try:
            executable = _client(self.client)
            command = _command(self.client, executable, self.session_id, self.write, model=self.model,
                               dock_call_id=self.dock_call_id)
            self.proc = subprocess.Popen(
                command, env=_environment(), cwd=project.ROOT, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1,
                start_new_session=True,
            )
            self.proc.stdin.write(self.prompt)
            self.proc.stdin.close()

            def read_stdout():
                try:
                    for line in self.proc.stdout:
                        result_queue.put(("stdout", line))
                finally:
                    result_queue.put(("stdout_done", None))

            def read_stderr():
                try:
                    for line in self.proc.stderr:
                        stderr.append(line.rstrip())
                        if len(stderr) > 30:
                            del stderr[0]
                finally:
                    result_queue.put(("stderr_done", None))

            threading.Thread(target=read_stdout, daemon=True).start()
            threading.Thread(target=read_stderr, daemon=True).start()
            stdout_done = False
            while not stdout_done or self.proc.poll() is None:
                if self.cancelled.is_set():
                    raise RuntimeError("Agent call cancelled")
                if time.monotonic() - started >= _timeout():
                    raise TimeoutError("Agent call timed out after %d seconds" % _timeout())
                try:
                    source, line = result_queue.get(timeout=0.2)
                except queue.Empty:
                    continue
                if source == "stdout_done":
                    stdout_done = True
                    continue
                if source != "stdout":
                    continue
                try:
                    record = json.loads(line)
                except (TypeError, json.JSONDecodeError):
                    continue
                for event in _normalize(self.client, record, seen_text):
                    if event["type"] == "session":
                        self.session_id = event["session_id"]
                    elif event["type"] == "text_delta":
                        emitted_text = True
                    elif event["type"] == "finished":
                        usage = event.get("usage")
                        continue
                    elif event["type"] == "error":
                        failure_detail = event["message"]
                        error_emitted = True
                    yield event
            if self.cancelled.is_set():
                raise RuntimeError("Agent call cancelled")
            code = self.proc.wait()
            if code:
                if error_emitted:
                    return
                detail = failure_detail or next((line for line in reversed(stderr) if line.strip()), None)
                raise RuntimeError(detail or "The client stopped before it could answer")
            if not emitted_text:
                raise RuntimeError("The client finished without an answer")
            yield {"type": "finished", "session_id": self.session_id, "usage": usage}
        except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
            _stop_process(self.proc)
            yield {"type": "error", "message": _error_message(str(exc), "The agent call failed")}
        finally:
            _stop_process(self.proc)
            if self.proc:
                for stream_handle in (self.proc.stdout, self.proc.stderr):
                    if stream_handle:
                        stream_handle.close()


def _delta(event, seen_text, key, text):
    if not isinstance(text, str) or not text:
        return []
    previous = seen_text.get(key, "")
    if text.startswith(previous):
        text, seen_text[key] = text[len(previous):], text
    elif previous.endswith(text):
        return []
    else:
        seen_text[key] = previous + text
    if not text:
        return []
    if event == "item.completed" and not previous:
        return [{"type": "text_delta", "text": part}
                for part in re.findall(r"\S+\s*|\s+", text)]
    return [{"type": "text_delta", "text": text}]


def _normalize(client, record, seen_text):
    events = []
    if client == "codex":
        kind = record.get("type", "")
        if kind in {"thread.started", "thread.resumed"} and record.get("thread_id"):
            events.append({"type": "session", "session_id": str(record["thread_id"])})
        item = record.get("item") if isinstance(record.get("item"), dict) else {}
        item_id = str(item.get("id") or record.get("item_id") or "answer")
        item_type = item.get("type") or record.get("item_type")
        text = item.get("text") or record.get("text")
        delta = record.get("delta")
        if isinstance(delta, dict):
            text = delta.get("text") or delta.get("content")
        elif isinstance(delta, str):
            text = delta
        if item_type in {"agent_message", "assistant_message", "message"}:
            events += _delta(kind, seen_text, item_id, text)
        elif kind in {"item.started", "item.completed"} and item_type:
            name = item.get("tool") or item.get("name") or item_type
            detail = item.get("command") or item.get("arguments") or item.get("input") or ""
            if isinstance(detail, (dict, list)):
                detail = json.dumps(detail, ensure_ascii=False, separators=(",", ":"))
            events.append({"type": "tool_activity", "name": str(name),
                           "status": "started" if kind.endswith("started") else "finished",
                           "detail": str(detail)[:300]})
        if kind == "turn.completed":
            events.append({"type": "finished", "session_id": None, "usage": record.get("usage")})
        if kind in {"error", "turn.failed"}:
            events.append({"type": "error", "message": _error_message(record, "Codex failed")})
        return events

    kind = record.get("type", "")
    if record.get("session_id") and kind in {"system", "result"}:
        events.append({"type": "session", "session_id": str(record["session_id"])})
    if kind == "stream_event":
        inner = record.get("event") if isinstance(record.get("event"), dict) else {}
        inner_kind = inner.get("type")
        delta = inner.get("delta") if isinstance(inner.get("delta"), dict) else {}
        block = inner.get("content_block") if isinstance(inner.get("content_block"), dict) else {}
        index = str(inner.get("index", "answer"))
        if inner_kind == "content_block_delta" and delta.get("type") == "text_delta":
            events += _delta(kind, seen_text, index, delta.get("text"))
        elif inner_kind == "content_block_delta" and delta.get("type") == "input_json_delta":
            key = "tool-input:" + index
            seen_text[key] = seen_text.get(key, "") + str(delta.get("partial_json") or "")
        elif inner_kind == "content_block_start" and block.get("type") == "tool_use":
            seen_text["tool:" + index] = str(block.get("name") or "tool")
            detail = block.get("input") or ""
            if isinstance(detail, (dict, list)):
                detail = json.dumps(detail, ensure_ascii=False, separators=(",", ":"))
            if detail:
                seen_text["tool-input:" + index] = str(detail)
            events.append({"type": "tool_activity", "name": str(block.get("name") or "tool"),
                           "status": "started", "detail": str(detail)[:300]})
        elif inner_kind == "content_block_stop" and "tool:" + index in seen_text:
            events.append({"type": "tool_activity", "name": seen_text.pop("tool:" + index),
                           "status": "finished", "detail": seen_text.pop("tool-input:" + index, "")[:300]})
    elif kind == "result":
        if record.get("errors") or record.get("error"):
            events.append({"type": "error", "message": _error_message(record, "Claude Code failed")})
        else:
            if not seen_text:
                events += _delta(kind, seen_text, "answer", record.get("result"))
            events.append({"type": "finished", "session_id": record.get("session_id"),
                           "usage": record.get("usage")})
    elif kind == "error":
        events.append({"type": "error", "message": _error_message(record, "Claude Code failed")})
    return events


def _unwrap_error(value):
    """Extract the innermost useful sentence from CLI JSON or encoded JSON."""
    for _ in range(8):
        if isinstance(value, dict):
            candidates = [value.get("error"), value.get("errors"), value.get("message")]
            value = next((item for item in candidates if item not in (None, "", [])), None)
            if value is None:
                return None
            continue
        if isinstance(value, list):
            value = next((item for item in value if item not in (None, "")), None)
            if value is None:
                return None
            continue
        if not isinstance(value, str):
            return str(value)
        text = value.strip()
        if not text:
            return None
        try:
            decoded = json.loads(text)
        except (TypeError, json.JSONDecodeError):
            return text
        if decoded == value:
            return text
        value = decoded
    return str(value)


def _error_message(record, fallback):
    message = workspace.redact(_unwrap_error(record) or fallback)
    return re.sub(r"^(?:(?:[A-Za-z_][\w.]*)?(?:Error|Exception)):\s*", "", message)


def stream(prompt, client, session_id=None, write=False, model=None, dock_call_id=None):
    """Return a cancellable iterator of normalized agent events."""
    if not isinstance(write, bool):
        raise ValueError("write must be true or false")
    from . import project_references
    prompt = project_references.augment(prompt)
    if dock_call_id:
        return _Stream(prompt, client, session_id, write, model, dock_call_id)
    return _Stream(prompt, client, session_id, write, model)


class CallControl:
    """Cancellation handle shared with the browser-owned agent call lifecycle."""
    def __init__(self):
        self.proc = None
        self.stdout = ""
        self.stderr = ""
        self.cancelled = threading.Event()

    def cancel(self):
        self.cancelled.set()
        _stop_process(self.proc)


def _run_structured(prompt, schema, client, write, model=None, control=None):
    executable = _client(client)
    control = control or CallControl()
    with tempfile.TemporaryDirectory(prefix="caddie-agent-") as directory:
        schema_path = str(Path(directory) / "schema.json")
        output_path = str(Path(directory) / "answer.json")
        Path(schema_path).write_text(json.dumps(schema))
        command = _command(client, executable, write=write, schema_path=schema_path,
                           output_path=output_path if client == "codex" else None,
                           model=model, tools=False)
        try:
            if control.cancelled.is_set():
                raise RuntimeError("Agent call cancelled")
            control.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, text=True, env=_environment(),
                                            cwd=project.ROOT, start_new_session=True)
            if control.cancelled.is_set():
                _stop_process(control.proc)
            stdout, stderr = control.proc.communicate(input=workspace.clean(prompt, 24000),
                                                      timeout=_timeout())
            control.stdout, control.stderr = stdout, stderr
        except subprocess.TimeoutExpired as exc:
            _stop_process(control.proc)
            raise TimeoutError("Agent call timed out after %d seconds" % _timeout()) from exc
        if control.cancelled.is_set():
            raise RuntimeError("Agent call cancelled")
        records = []
        try:
            decoded = json.loads(stdout)
        except (TypeError, json.JSONDecodeError):
            decoded = None
        if isinstance(decoded, dict):
            records.append(decoded)
        elif isinstance(decoded, list):
            records.extend(item for item in decoded if isinstance(item, dict))
        for line in ([] if records else stdout.splitlines()):
            try:
                item = json.loads(line)
            except (TypeError, json.JSONDecodeError):
                continue
            if isinstance(item, dict):
                records.append(item)
        result = next((item for item in reversed(records) if item.get("type") == "result"), {})
        structured = result.get("structured_output")
        has_structured_result = client == "claude" and structured is not None and not result.get("errors")
        if control.proc.returncode and not has_structured_result:
            detail = next((_error_message(item, "") for item in reversed(records)
                           if _error_message(item, "")), None)
            detail = detail or next((line for line in reversed(stderr.splitlines()) if line.strip()), None)
            detail = detail or "The client stopped before it could answer"
            raise RuntimeError(_error_message(detail, "The client stopped before it could answer"))
        if client == "codex":
            raw = Path(output_path).read_text() if Path(output_path).exists() else ""
        else:
            raw = json.dumps(structured) if structured is not None else str(result.get("result") or "")
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("The client did not return valid JSON") from exc
        return value


def _validate(value, schema, path="$"):
    if not isinstance(schema, dict):
        raise ValueError("schema must be a JSON object")
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(path + " is not one of the allowed values")
    expected = schema.get("type")
    matches = {"object": isinstance(value, dict), "array": isinstance(value, list),
               "string": isinstance(value, str), "number": isinstance(value, (int, float)) and not isinstance(value, bool),
               "integer": isinstance(value, int) and not isinstance(value, bool), "boolean": isinstance(value, bool),
               "null": value is None}
    if expected and not (any(matches.get(item, False) for item in expected) if isinstance(expected, list) else matches.get(expected, False)):
        raise ValueError(path + " has the wrong type")
    if isinstance(value, dict):
        required = schema.get("required", [])
        missing = [key for key in required if key not in value]
        if missing:
            raise ValueError(path + " is missing " + ", ".join(missing))
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = [key for key in value if key not in properties]
            if extra:
                raise ValueError(path + " has unexpected property " + extra[0])
        for key, item in value.items():
            child = properties.get(key, schema.get("additionalProperties"))
            if isinstance(child, dict):
                _validate(item, child, path + "." + key)
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", float("inf")):
            raise ValueError(path + " has the wrong number of items")
        for index, item in enumerate(value):
            _validate(item, schema["items"], "%s[%d]" % (path, index))
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", float("inf")):
            raise ValueError(path + " has the wrong length")
        if schema.get("pattern") and not re.search(schema["pattern"], value):
            raise ValueError(path + " does not match its pattern")


def ask(prompt, schema, client, write=False, model=None, control=None):
    """Return one CLI-constrained, locally validated JSON object."""
    if not isinstance(write, bool):
        raise ValueError("write must be true or false")
    if not isinstance(schema, dict) or schema.get("type") not in (None, "object"):
        raise ValueError("schema must describe a JSON object")
    from . import project_references
    prompt = project_references.augment(prompt)
    value = _run_structured(prompt, schema, client, write, model=model, control=control)
    if not isinstance(value, dict):
        raise ValueError("The client response is not a JSON object")
    _validate(value, schema)
    return value
