# Orchestration state machine — v1 (single-operator scope)

The full design (§11, §12) describes a persistent, hash-chained, crash-recoverable state machine
with immutable off-host replication. That's real engineering weight aimed at a multi-operator,
long-running system. For a single-operator local research project (see `research_bot/docs/CONTEXT.md`
"Single-Operator Mode"), building that now would be premature — there's no second operator to
coordinate with, and no untrusted host to defend the audit trail against.

**v1 scope**: keep the same state sequence (§11) and the same discipline (every transition
recorded, re-entry with the same input is a no-op, in-flight proofs are requeued not treated as
complete), but implement it as:

- `campaigns/<id>/manifest.json` — one JSON file, a `status` field holding the current state
  name, updated in place.
- `campaigns/<id>/audit/log.jsonl` — plain append-only JSONL, one line per transition
  (`{timestamp, from_state, to_state, actor, note}`). Not cryptographically hash-chained yet.
- Git as the off-host replication and tamper-evidence mechanism already in place: every
  campaign directory gets committed and pushed to `alirafiqmalik/bluetooth-tesbed` (already
  wired up this session), which gives change history and off-host backup without building a
  bespoke hash-chain system.

**Deferred to a later revision, only if a second operator or untrusted host ever enters the
picture**: cryptographic hash-chaining of the audit log, periodic signing, a real crash-recovery
daemon rather than "re-run the script and let it read the manifest's current state."

## State sequence (unchanged from §11)

```
IDLE -> RECON-CORPUS -> MODEL-PLAN -> GATE1
     -> BUILD -> VALIDATE -> PROVE -> CLASSIFY
     -> NOVELTY/PRIOR-ART -> GATE2 -> TEST-GATEWAY
     -> EXECUTE -> STORE -> FEEDBACK -> IDLE
```

For this workspace's current state (see `campaigns/campaign-000-baseline/`), the real work
already done this session maps onto this sequence as follows: `RECON-CORPUS` (the CVE research,
now in `research_bot/corpus/`) and `MODEL-PLAN` through `PROVE` (the SAPIC+ model + 7 verified
lemmas) are done. `GATE1` was implicitly satisfied (the model was reviewed and refined across
this session's conversation, retroactively formalized in `model-plan-001`). Everything from
`NOVELTY/PRIOR-ART` onward is not started — no lab experiment has been Gate-2-authorized yet,
since the dual-source harness capability doesn't exist yet (see capability-mapping.md).
