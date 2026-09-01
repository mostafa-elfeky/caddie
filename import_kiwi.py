#!/usr/bin/env python3
"""Bring the Kiwi TCMS execution history into the board's run files.

The 111 cases that predate this tool were executed in Kiwi in July 2026, and
that record lived only inside its MariaDB volume. Without it the board says
"never run" about cases that have passed 264 times, which is exactly the lie
the history is supposed to prevent — so the verdicts are imported once, into
ordinary run files under `tools/console/qa/runs/`, and Kiwi is not needed again.

Read-only against Kiwi: it starts the database container if it is stopped and
runs SELECTs. It never writes to Kiwi and never touches its volumes.

    tools/console/import_kiwi.py [--dry-run]

Re-running it overwrites the imported run files and nothing else; the files it
writes are named `kiwi-<run id>-<slug>.json`, so a locally-recorded run of the
same name is not possible.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build  # noqa: E402
import store  # noqa: E402

CONTAINER = "trynbuy-kiwi-db"

# Kiwi's statuses are richer than the four a verdict can be. ERROR is a failure
# with a different cause, not a different outcome; WAIVED is a case someone
# decided not to run, which is what BLOCKED means here. IDLE, RUNNING and PAUSED
# are not verdicts at all and are dropped rather than guessed at.
STATUS = {"PASSED": "PASS", "FAILED": "FAIL", "ERROR": "FAIL",
          "BLOCKED": "BLOCKED", "WAIVED": "BLOCKED"}

# A Kiwi run's name carried its environment, because Kiwi had no field for one.
ENVIRONMENT = [
    (r"iOS EN", "Mobile EN — iOS"),
    (r"iOS AR", "Mobile AR — iOS"),
    (r"Android EN", "Mobile EN — Android"),
    (r"Android AR", "Mobile AR — Android"),
    (r"Web EN.*(375x812|Mobile viewport)", "Web EN — Mobile viewport"),
    (r"Web AR.*(375x812|Mobile viewport)", "Web AR — Mobile viewport"),
    (r"Web EN", "Web EN — Desktop"),
    (r"Web AR", "Web AR — Desktop"),
]
# Runs that were service-level rather than in a browser. Calling these
# "Web EN — Desktop" would be tidier and false.
FALLBACK = "Service — deterministic"


def _password() -> str:
    """From the container's own environment — not from a file in the repo."""
    out = subprocess.run(
        ["docker", "inspect", CONTAINER, "--format", "{{range .Config.Env}}{{println .}}{{end}}"],
        capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        if line.startswith("MARIADB_PASSWORD="):
            return line.split("=", 1)[1]
    raise SystemExit(f"{CONTAINER} does not expose MARIADB_PASSWORD")


def _query(password: str, sql: str) -> list[list[str]]:
    """Tab-separated rows. Every column must be aliased: the batch client names
    an unaliased expression after its own text, and a multi-line expression then
    produces a multi-line header."""
    proc = subprocess.run(
        ["docker", "exec", CONTAINER, "mariadb", "-ukiwi", f"-p{password}", "kiwi",
         # No --raw: the batch client then escapes newlines and tabs inside a
         # comment, which is the only reason a row stays one line.
         "--batch", "-e", sql],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.strip() or "query failed")
    lines = [l for l in proc.stdout.splitlines() if l and not l.startswith("mariadb:")]
    return [line.split("\t") for line in lines[1:]]  # drop the header row


def _environment(run_summary: str) -> str:
    for pattern, name in ENVIRONMENT:
        if re.search(pattern, run_summary, re.I):
            return name
    return FALLBACK


def _stamp(value: str) -> str:
    return value.split(".")[0].replace(" ", "T") + "Z" if value and value != "NULL" else ""


def main(argv: list[str]) -> int:
    dry = "--dry-run" in argv
    if subprocess.run(["docker", "start", CONTAINER],
                      capture_output=True).returncode != 0:
        raise SystemExit(f"could not start {CONTAINER} — is Docker running?")
    password = _password()

    # Wait for the socket; a just-started MariaDB refuses the first few queries.
    for _ in range(30):
        try:
            _query(password, "select 1;")
            break
        except SystemExit:
            subprocess.run(["sleep", "1"])
    else:
        raise SystemExit(f"{CONTAINER} did not accept a connection")

    rows = _query(password, """
        select e.id as exec_id, r.id as run_id, r.summary as run_summary,
               c.requirement as case_id, s.name as status_name,
               coalesce(u.username, '') as tested_by,
               (select max(h.history_date) from testruns_historicaltestexecution h
                  where h.id = e.id) as at,
               coalesce((select cm.comment from django_comments cm
                  where cm.object_pk = e.id and cm.content_type_id = 40
                  order by cm.submit_date desc limit 1), '') as note
          from testruns_testexecution e
          join testruns_testrun r on r.id = e.run_id
          join testcases_testcase c on c.id = e.case_id
          join testruns_testexecutionstatus s on s.id = e.status_id
          left join auth_user u on u.id = e.tested_by_id
         where c.requirement like 'QA-%'
         order by r.id, c.requirement;
    """)

    known = {c["id"] for c in build.read()["cases"]}
    runs: dict[int, dict] = {}
    skipped, unknown = 0, set()

    for row in rows:
        if len(row) != 8:
            raise SystemExit(f"unexpected row shape from Kiwi: {row!r}")
        exec_id, run_id, summary, case_id, status, by, at, note = row
        verdict = STATUS.get(status)
        if not verdict:
            skipped += 1
            continue
        if case_id not in known:
            unknown.add(case_id)
            continue
        run = runs.setdefault(int(run_id), {
            "id": store.slug(f"kiwi-{run_id}-{summary}"),
            "title": summary,
            "created": "",
            "source": "kiwi-tcms",
            "results": {},
        })
        stamp = _stamp(at)
        run["created"] = min(run["created"] or stamp, stamp) if stamp else run["created"]
        run["results"].setdefault(case_id, {})[_environment(summary)] = {
            "status": verdict,
            # The comment is the evidence someone wrote at the time; keep it
            # whole, including its "Evidence/report:" pointer.
            "note": note.replace("\\n", " ").strip(),
            "by": f"kiwi:{by}" if by else "kiwi",
            "at": stamp,
            # The case text has moved since; claiming a version would be a guess.
            "fingerprint": "",
        }

    verdicts = sum(len(v) for r in runs.values() for v in r["results"].values())
    print(f"{len(rows)} executions read, {verdicts} verdicts in {len(runs)} runs"
          f"{f', {skipped} not a verdict' if skipped else ''}"
          f"{f', {len(unknown)} unknown case ids' if unknown else ''}")
    if unknown:
        print("  unknown:", ", ".join(sorted(unknown)))
    if dry:
        for run in sorted(runs.values(), key=lambda r: r["id"]):
            print(f"  {run['id']:<52} {len(run['results']):>3} cases  {run['created']}")
        return 0

    for run in runs.values():
        store.write(run)
    print(f"wrote {len(runs)} run files to tools/console/qa/runs/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
