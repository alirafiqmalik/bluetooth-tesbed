# ModelPlan 001 — Classic Audio Multipoint (retroactive)

**Status**: retroactively documented against an already-built, already-Gate-1-would-have-approved
model, per ADR-0001 (absorb existing work). This is the first worked example of the ModelPlan
shape (§5.2), not a new proposal — `model/classic-audio-multipoint.spthy` and its lemma
extension already exist and are Tamarin-verified. Written now so the bot's ModelPlan format has
one real, complete instance to work from instead of only the abstract schema.

## Scope

Headphones (MPMD "middle device", MPS 1.0 §3.1) holding two independent BR/EDR ACL links —
tablet-analog (`'Tablet'`) and laptop-analog (`'Laptop'`) — modeling the reported symptom:
pausing one source causes repeated disconnect/reconnect instead of a plain AVDTP Suspend.

## Spec clauses (citations)

- GAVDP 3.1.2/3.1.3/3.1.4: Open/Streaming/Suspend state machine.
- AVDTP 6.4, 8.5: Start (0x07), Close (0x08), Suspend (0x09), Abort (0x0A) signal IDs; 6.12
  "either device may start a stream"; 9.11 state-inconsistency/signaling-loss recovery.
- AVRCP 4.4.1, 6.7.1/6.7.2: Pass Through Pause, playback-status notification.
- AVCTP 4.2, 11.2.3: one AVCTP connection per PSM per ACL link; control-channel disconnect
  distinct from stream suspend.
- MPS 1.0 §3.1, §4.1.12: MPMD arrangement definition; the AVP Suspension Procedure explicitly
  scoped to MPSD (single device, two profile pairs), **not** MPMD — this is the specification
  gap the whole model exists to expose, not an oversight in our model.
- Core Vol 4 Part E §7.7.3/§7.7.5: Connection Complete / Disconnection Complete events; Core
  Vol 1 Part F: reason codes 0x13 (remote-terminated), 0x16 (local-host-terminated).

## Entities, state, messages, events

See the model file header directly (`model/classic-audio-multipoint.spthy`) for the full,
current list — duplicating it here would drift out of sync. Summary: `Source(Self, HP)` role
(Tablet/Laptop), `HeadphonesLink(HP, Self, Other)` role; global store keys `acl`, `sid`,
`avdtp-stream`, `active-source`; 12 named trace events from `ConnectAttempt` through
`ActiveSourceAssigned`.

## Adversary capabilities

Standard Dolev-Yao control of the public channel (message reordering/injection between Source
and Headphones). No principal compromise, no key material modeled — MODEL ASSUMPTION A1 in the
file header. Explicitly flagged in the corpus (`attack-003`'s limitations) as a real difference
from a genuine BR/EDR session, which is bound to an actual paging event that can't be forged the
way an unauthenticated symbolic message can.

## Property templates (the 7 lemmas)

See `research_bot/gateway/capability-mapping.md` for the full lemma -> harness-action table.
Summary of classes: 2 sanity/reachability (guard against vacuous results), 2 reachability
matching the reported symptom directly, 3 state-consistency (one of which — `..._unordered` —
is the standout finding: no arbitration check exists at all in the Start-acceptance path).

## Mapping to prior catalog items

None of the three corpus entries (`research_bot/corpus/`) name this exact scenario. The closest,
`attack-001-airoha-race-chain`, shares only the "second connection displaces the first" surface
symptom, via an unrelated debug-protocol mechanism. This model is not a reproduction of any
catalog entry — it is original modeling of a documented specification gap (MPS §3.1/§4.1.12),
per the corpus's own negative finding (no MPS-specific CVE exists).

## SAPIC+ profile and backends

Untyped, no custom builtins beyond tuples/pattern-matching. Exports: native `spthy` (clean,
Theory loaded/translated/closed, 0 errors, tamarin-prover 1.12.0). `msr`/`spthytyped`: not
independently re-verified in this pass. `proverif`: confirmed backend-incompatible (hyphenated
tags need a mechanical fix, and the `[assumeCell]` state-channel annotation isn't accepted by
the installed ProVerif 2.05 — recorded as `unsupported-under-profile`, not a property result).
`deepsec`: not applicable (no equivalence/privacy query in this property set).

## Abstraction ledger

The model file's own header carries this as 10 numbered MODEL ASSUMPTIONS (A1-A10) — the
canonical source, not duplicated here. Headline items: A5 (MPS's Suspension Procedure
deliberately NOT modeled as governing MPMD — the gap under study, not an omission), A6 (the
headphones' post-Suspend policy modeled as an honest nondeterministic choice among the
documented failure-boundary outcomes, no branch asserted as "what real firmware does"), A8
(unbounded replication over-approximates real single-session-per-identity behavior, needed to
represent "repeated" cycles).

## Expected lab observation

Full table in `research_bot/gateway/capability-mapping.md`. Requires the not-yet-built
dual-source arbitration harness for 5 of 7 lemmas; 2 of 7 are `formal-only`/`not-lab-observable`
by design, not a gap to close.
