#!/usr/bin/env python3
"""Bring production's store configuration up to what local runs.

Generates SQL on stdout; it changes nothing by itself. `sync-stores-to-prod.sh`
is what feeds it to the VM.

Three things this deliberately does NOT copy, because local's value is worse
than production's or is not local's to give:

  * ``id``/timestamps — prod's own identity and audit trail.
  * logos — prod serves ``/api/files/store-logos/N`` from its own file store,
    where local points at ``/core-api/...`` ids prod doesn't have, or at the
    merchant's CDN. Copying would swap self-hosted images for hotlinks. A store
    prod has never seen brings its logo with it; the rest keep theirs.
  * ``storefront_api_token`` — a credential column. None of these stores has
    one (only the fixture does, and the fixture is excluded), so there is
    nothing to move and no reason to write to that column at all.

Publication is its own step, not a column copy. ``store_status`` LIVE means
every shopper sees the storefront with no token, so a store is published only
when the approval on it names a person. Four stores here read
``merchant_approved_by = 'local-dev-not-real-consent'`` — flipped in bulk on a
laptop to see the pages render — and they land in PREVIEW until someone says
otherwise.
"""
import json, subprocess, sys

FIXTURE = "RAFEEQY_FIXTURE"        # ours, for testing — never leaves this machine
NOT_CONSENT = "local-dev-not-real-consent"

SKIP = {"id", "created_at", "updated_at", "logo_url", "mini_logo_url",
        "logo_ar_url", "preview_token", "preview_token_expires_at",
        "storefront_api_token", "store_status", "merchant_approved_at",
        "merchant_approved_by"}


def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def query(sql):
    out = subprocess.run(
        ["docker", "exec", "basetah-postgres", "psql", "-U", "trynbuy",
         "-d", "rafeeqy", "-A", "-t", "-c", sql],
        capture_output=True, text=True, check=True).stdout.strip()
    return json.loads(out) if out else []


stores = [s for s in query(
    "select json_agg(row_to_json(t) order by t.provider_code) "
    "from (select * from app.config_store where store_hub is true "
    "   or provider_code in (select store_code from app.store_document)) t")
    if s["provider_code"] != FIXTURE]

docs = [d for d in query(
    "select json_agg(row_to_json(t) order by t.store_code, t.doc_hash) "
    "from (select store_code, doc_hash, doc::text as doc, created_by "
    "      from app.store_document) t")
    if d["store_code"] != FIXTURE]

codes = [s["provider_code"] for s in stores]
publish = [s for s in stores
           if s["store_status"] == "LIVE" and s["merchant_approved_by"] != NOT_CONSENT]
hold = [s for s in stores
        if s["store_status"] == "LIVE" and s["merchant_approved_by"] == NOT_CONSENT]

w = sys.stdout.write
w("BEGIN;\n\n")

w("-- Documents first: a hash pointer with no document behind it renders nothing.\n")
w("-- They are content-addressed, so re-sending one is a no-op by definition.\n")
for d in docs:
    w("INSERT INTO app.store_document (store_code, doc_hash, doc, created_by)\n"
      "VALUES (%s, %s, %s::jsonb, %s)\nON CONFLICT (store_code, doc_hash) DO NOTHING;\n"
      % (lit(d["store_code"]), lit(d["doc_hash"]), lit(d["doc"]), lit(d["created_by"])))
w("\n")

cols = [c for c in stores[0] if c not in SKIP]

w("-- Configuration. A store prod already knows keeps its identity, logos and\n")
w("-- publication state; everything else comes from local.\n")
for s in stores:
    sets = ",\n       ".join("%s = %s" % (c, lit(s[c])) for c in cols)
    w("UPDATE app.config_store\n   SET %s,\n       updated_at = NOW()\n"
      " WHERE provider_code = %s;\n\n" % (sets, lit(s["provider_code"])))

w("-- Stores prod has never seen arrive whole, logos included — but a new store\n")
w("-- arrives unpublished if its approval is the laptop marker, same as an old one.\n")
for s in stores:
    row = {c: v for c, v in s.items() if c not in {"id", "created_at", "updated_at"}}
    if row["merchant_approved_by"] == NOT_CONSENT:
        row["store_status"] = "PREVIEW"
        row["merchant_approved_at"] = None
        row["merchant_approved_by"] = None
    w("INSERT INTO app.config_store (%s)\nSELECT %s\n"
      " WHERE NOT EXISTS (SELECT 1 FROM app.config_store WHERE provider_code = %s);\n\n"
      % (", ".join(row), ", ".join(lit(v) for v in row.values()), lit(s["provider_code"])))

w("-- Publication. LIVE is public with no token, so only approvals naming a\n")
w("-- person go out; the rest wait in PREVIEW for a real answer.\n")
for s in publish:
    w("UPDATE app.config_store\n   SET store_status = 'LIVE',\n"
      "       merchant_approved_at = %s,\n       merchant_approved_by = %s,\n"
      "       updated_at = NOW()\n WHERE provider_code = %s;\n"
      % (lit(s["merchant_approved_at"]), lit(s["merchant_approved_by"]),
         lit(s["provider_code"])))
w("\n")

w("-- Every hash a store points at must have a document behind it.\n")
w("SELECT 'DANGLING: ' || provider_code || ' ' || h AS problem\n"
  "  FROM app.config_store c,\n"
  "       LATERAL (VALUES (c.published_doc_hash), (c.draft_doc_hash), (c.approved_doc_hash)) v(h)\n"
  " WHERE h IS NOT NULL\n"
  "   AND NOT EXISTS (SELECT 1 FROM app.store_document d\n"
  "                    WHERE d.store_code = c.provider_code AND d.doc_hash = v.h);\n\n")

w("SELECT provider_code, store_status, store_hub, merchant_approved_by,\n"
  "       left(published_doc_hash, 12) AS published\n"
  "  FROM app.config_store WHERE provider_code IN (%s) ORDER BY 1;\n\n"
  % ", ".join(lit(c) for c in codes))
w("COMMIT;\n")

sys.stderr.write(
    "stores: %d   documents: %d\n  publish: %s\n  hold at PREVIEW: %s\n"
    % (len(stores), len(docs),
       ", ".join(s["provider_code"] for s in publish) or "none",
       ", ".join(s["provider_code"] for s in hold) or "none"))
