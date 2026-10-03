#!/usr/bin/env python3
"""Record one verdict from a shell.

    ./record.py <case> <environment> <PASS|FAIL|BLOCKED|IDLE> [note] [by]

Posts to a running console so that one code path writes the file. If it is not
up this writes directly, because an agent finishing a long pass should not lose
its verdicts to a stopped server.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
import store  # noqa: E402
import cli_client

PORT = int(os.environ.get("CONSOLE_PORT", "7777"))


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    case_id, environment, status = argv[1], argv[2], argv[3].upper()
    note = argv[4] if len(argv) > 4 else ""
    by = argv[5] if len(argv) > 5 else "cli"
    run_id = os.environ.get("QA_RUN", "current")

    payload = json.dumps({
        "case": case_id, "environment": environment,
        "status": status, "note": note, "by": by,
    }).encode("utf-8")
    try:
        cli_client.request(f"/api/qa/runs/{run_id}/result", json.loads(payload))
    except urllib.error.HTTPError as exc:
        print(exc.read().decode("utf-8", "replace"), file=sys.stderr)
        return 1
    except (urllib.error.URLError, OSError, ValueError):
        # The console is not running — the file is the system of record either way.
        try:
            known = {c["id"]: c for c in build.read()["cases"]}
            store.record(run_id, case_id, environment, status, note, by,
                         known.get(case_id, {}).get("fingerprint", ""))
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
    print(f"{case_id}  {environment}  {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
