---
name: buildcompass-data
description: First-party guidance for data change verification.
license: MIT
metadata:
  version: "1.0.0"
---

Read actual models, access rules, migrations, and transaction boundaries. Preserve existing data; add migrations through the project migration system. For competing writes use constraints and transactions appropriate to the selected database and test simultaneous requests. Verify authorization at the record boundary, retry/idempotency behavior, and recovery after interrupted work. Explain data/schema rollback limits. Never infer database unsuitability from its name or a generic user count.
