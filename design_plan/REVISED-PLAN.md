# Revised plan — Bluetooth Formal-Model Security Research Bot, Classic Multipoint scope

Supersedes the generic scope of `bluetooth_formal_research_bot_revised_design.md` for this
project's actual first release. That document remains the full reference architecture; this
document records what was decided, why, and what concretely exists as a result of this session's
grilling session (see `CONTEXT.md` and `docs/adr/0001`-`0004`).

## What changed from the original design

1. **Not a from-scratch system.** Absorbs `model/` (SAPIC+ models) and `code/linux/harness/`
   (live lab harness) as the model-fragment library and the approved lab harness, rather than
   building parallel generic versions of either (ADR-0001).
2. **New orchestration code lives at `research_bot/`**, top-level, sibling of `model/`/`code/`
   (ADR-0002) — not nested under `code/`, which keeps its existing narrower meaning.
3. **Scope narrowed to Classic Bluetooth Multipoint** (BR/EDR MPMD/MPSD, per MPS 1.0) plus
   single-device BR/EDR pairing-security checks — not BR/EDR+LE pairing broadly, and explicitly
   not Mesh or the LE pairing work already validated (ADR-0003).
4. **Single-operator mode**: Gate 1 and Gate 2 are both approved by the same person. The
   two-gate *structure* is kept; the multi-reviewer *assumption* is dropped.
5. **Toolchain is now actually pinned**, not living in an ephemeral session scratch directory
   (ADR-0004): `tamarin-prover` 1.12.0 + `maude` 3.3.1 permanently at `~/.local/bin/`.
6. **Orchestration state machine is a lightweight v1** (plain JSON manifest + append-only
   JSONL + git for off-host replication), not the full hash-chained system — deferred until a
   second operator or untrusted host actually enters the picture
   (`research_bot/orchestration/state-machine-v1.md`).

## What now concretely exists

```
design_plan/
  CONTEXT.md                              domain glossary for this design
  docs/adr/0001-0004                      the four decisions above
  REVISED-PLAN.md                         this file

research_bot/
  corpus/                                 3 seeded CVE records + README (from .temp/research-notes-cves.md)
  model_plans/model-plan-001-...          retroactive ModelPlan for the existing SAPIC+ model
  gateway/
    device-registry.json                  3 registered targets + 2 harness hosts + 1 explicit exclusion
    capability-mapping.md                 THE key artifact: all 7 lemmas mapped to harness actions or
                                           marked formal-only/not-lab-observable, per §8's requirement
  orchestration/state-machine-v1.md       lightweight state-machine scope
  templates/                              empty -- no SAPIC+ modeling templates authored yet (see below)

campaigns/
  campaign-000-baseline/                  this session's work, retroactively filed as campaign 0:
                                           manifest, model-plan pointer, corpus snapshot pointer,
                                           model pointer, proof verdicts, audit log
```

## What is a real, named build item (not yet built)

**The dual-source arbitration harness.** Everything else in this plan can be read and reasoned
about today; this is the one piece of code standing between the formal results and any real
Gate-2 lab experiment for 5 of the 7 lemmas (the other 2 are correctly `formal-only`/
`not-lab-observable`, not a gap). Scope, per `research_bot/gateway/capability-mapping.md`:

- Orchestrate two simultaneous BR/EDR sources (laptop + Pixel) connected to one registered
  headphone target.
- Two pause-trigger modes, both required: `direct-avdtp` (BlueZ media/transport D-Bus API,
  laptop side implementable now) and `real-media` (real audio + real OS media-session pause;
  Linux side via MPRIS/`playerctl`, **Pixel side is an open to-do**, deliberately deferred).
- Simultaneous, timestamp-correlated capture on both hosts (`btmon` + Android `btsnoop`).
- Highest-priority target lemma: `symptom_acl_teardown_without_avdtp_close` — the original
  reported bug symptom.

## research_bot/templates/ is intentionally empty

The design's §5.3 constrained-model-construction step (approved templates/mutation operators)
has no content yet because we've only ever hand-built one model. Extracting reusable templates
from a sample size of one would be premature generalization — revisit once a second model
(e.g. a SAPIC+ fragment for `attack-001-airoha-race-chain`, noted as a natural next step in
`research_bot/corpus/README.md`) exists to generalize *from*.

## Open items — see `design_plan/OPEN-QUESTIONS.md`

Things genuinely undecided, unknown, or needing your input, compiled separately per your
instruction to review them at the end rather than stopping after each one.
