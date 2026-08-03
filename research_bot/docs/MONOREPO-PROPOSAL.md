# Monorepo layout proposal

**Status: applied.** All moves below were executed with `git mv` (history preserved) and
cross-references updated repo-wide. Kept as the historical record of why the move happened,
not as a pending proposal.

Written after a full survey of the current tree (post-Blacktooth work). The moves are mechanical
(`git mv`, preserving history) but touch enough files that it's worth confirming before executing,
per the same discipline used for every other structural decision this project has made (see
`research_bot/docs/adr/`).

## Three real problems found, not just tidiness

1. **The harness and the rest of `research_bot/` live in two unrelated top-level trees.**
   ADR-0001 explicitly declared `code/linux/harness/` a first-class component of the bot design
   (the model-fragment library and the approved lab harness), yet it still physically sits
   three levels deep under `code/`, alongside `code/android/` and `code/mac/` -- which are a
   categorically different thing (passive capture/log-conversion helpers for the *original*
   bug-diagnosis workflow, not an active protocol-testing harness). The harness has grown to 9
   Python files (`blue_dbus.py`, `recon.py`, `pairing_probe.py`, `btmon_parse.py`,
   `a2dp_source.py`, `media_source.py`, `multipoint_probe.py`, `keepalive_monitor.py`,
   `blacktooth_precondition_check.py`) and is squarely a `research_bot` concern now, not a
   `code/` capture-tool.

2. **`design_plan/` and `research_bot/` are really one subject split into two siblings.**
   `design_plan/` contains nothing except `research_bot`'s own glossary (`CONTEXT.md`), its
   ADRs, its revised plan, and its open questions -- there is no independent content in
   `design_plan/` that isn't about `research_bot`. The split exists only because
   `design_plan/` was created during the grilling session before `research_bot/` existed as a
   code tree, not because they're different things.

3. **`.temp/` mixes permanent research findings with actual scratch space.** The name and the
   root README's own description ("Working notes derived from the specifications") say
   ephemeral, but it now holds real, load-bearing research deliverables that nothing else
   references by a more permanent path: `scenario-protocol-map.md`, `classic-audio-notes.md`,
   `le-audio-notes.md`, `capture-analysis-checklist.md`,
   `multipoint-external-device-threat-model.md`, `research-notes.md`, `research-notes-cves.md`,
   and now `papers/`. Mixed in with genuinely disposable content: `spec-text/` (bulk extracted
   spec text, regenerable), `download-pages/`, and `python-cache-before-reorg/` (literally named
   for a cleanup that never happened -- dead weight, safe to delete outright).

## Proposed tree

```
research_bot/                    # the bot project, unified (absorbs design_plan/ + the harness)
  docs/
    CONTEXT.md                   # <- design_plan/CONTEXT.md
    REVISED-PLAN.md              # <- design_plan/REVISED-PLAN.md
    OPEN-QUESTIONS.md            # <- design_plan/OPEN-QUESTIONS.md
    reference-design.md          # <- design_plan/bluetooth_formal_research_bot_revised_design.md
    adr/                         # <- design_plan/docs/adr/*
  corpus/                        # unchanged
  model_plans/                   # unchanged
  templates/                     # unchanged (empty, pending a 2nd model -- see corpus/README.md)
  gateway/                       # unchanged
  orchestration/                 # unchanged
  harness/                        # <- code/linux/harness/* (the executable, live-hardware harness)

model/                           # unchanged -- SAPIC+ models, already a clean, focused directory
campaigns/                       # unchanged -- per-run evidence store, sibling of logs/
specs/                           # unchanged -- official spec PDFs

research-notes/                  # <- promoted out of .temp/: permanent findings, not scratch
  scenario-protocol-map.md
  classic-audio-notes.md
  le-audio-notes.md
  capture-analysis-checklist.md
  multipoint-external-device-threat-model.md
  research-notes.md
  research-notes-cves.md
  papers/                        # <- .temp/papers/ (gitignored PDFs + README, unchanged content)

.temp/                           # true scratch only, after the above move out
  spec-text/                     # bulk extracted spec text (regenerable from specs/*.pdf)
  download-pages/
  # python-cache-before-reorg/ deleted outright -- dead weight, not moved anywhere

capture-tools/                   # <- code/ renamed: platform capture/diagnostic tools for the
  android/                          *original* bug-diagnosis workflow, distinct from research_bot's
  mac/                              live-testing harness
  bt_harness.py
  tests/
  requirements.txt

logs/                            # unchanged
archive/                         # unchanged -- untouched legacy project
.gitignore, README.md            # unchanged at root
```

## What does NOT change

- `archive/`'s internal structure -- it's a separate, already-legacy project; disturbing it
  gains nothing and risks losing its own history/context.
- `model/`, `campaigns/`, `specs/`, `logs/` -- already clean, single-purpose, no overlap issues.
- Every file's actual content -- this is a pure directory-layout move, not a rewrite.

## Secondary, smaller items bundled in

- Delete `.temp/python-cache-before-reorg/` outright (not moved -- it's stale `.pyc` files from
  a cleanup that never finished, and `.gitignore` already ignores `__pycache__/` generally).
- Root-level `session-history.log` moves to `logs/session-history.log` -- a loose scratch file
  at the repo root doesn't fit anywhere else's convention.
- Update the root `README.md`'s directory-layout section to match (it already needed a pass
  after `research_bot/`/`campaigns/`/`design_plan/` were added without updating every reference).

## Optional, not recommended yet: a `CONTEXT-MAP.md`

The domain-modeling skill's own convention is that when a repo has genuinely separate contexts,
a root `CONTEXT-MAP.md` should point to each one. This repo arguably now has two: the original
Classic Multipoint bug investigation (`model/`, `capture-tools/`, `specs/`, `research-notes/`)
and the generic bot-infrastructure meta-project (`research_bot/`). I'm not proposing this now --
`research_bot/CONTEXT.md` already covers the bot side adequately, and the original-investigation
side has never needed its own formal glossary. Worth revisiting only if that changes.

## Why propose rather than just do it

Every prior structural decision this session (ADR-0001 through 0004) went through explicit
confirmation before being applied, even though each individual decision was easy to reverse on
its own. This one touches ~15 files across 4 top-level directories in one pass -- worth the same
courtesy, especially since `git mv` history-preservation is easy to get right in one careful
pass and easy to make messy by rushing it.
