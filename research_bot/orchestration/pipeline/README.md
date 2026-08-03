# Pipeline: the runnable state machine

This is the code implementation of `research_bot/orchestration/state-machine-v1.md`, driving one
`campaigns/<id>/` through design §11's sequence:

```
IDLE -> RECON-CORPUS -> MODEL-PLAN -> GATE1
     -> BUILD -> VALIDATE -> PROVE -> CLASSIFY
     -> NOVELTY-PRIOR-ART -> GATE2 -> TEST-GATEWAY
     -> EXECUTE -> STORE -> FEEDBACK -> IDLE
```

## Layout

```
campaign.py          Campaign: wraps campaigns/<id>/manifest.json + audit/log.jsonl
stage_base.py         Stage / StageResult -- the contract every stage implements
runner.py             STATE_SEQUENCE + PipelineRunner: decides what runs next, nothing else
dispatch_table.py     the fixed, hard-coded set of harness actions EXECUTE may call
cli.py                operator entry point (status / step / run / gate)
stages/               one file per state, each independent of its neighbors
tests/                unit tests against a throwaway tmp-dir campaign, no hardware required
```

Each stage only depends on `campaign.py` and `stage_base.py` -- never on another stage module
directly. A stage reads what it needs from the campaign directory (usually the previous stage's
output file) and writes its own output there. This is what keeps the stages independently
navigable: to understand or change `PROVE`, you only ever need `stages/prove.py` plus the shape
of `proofs/verdicts.json`.

## Why a stage returns `to_state=None`

Two different situations both mean "don't advance," and `StageResult.ok` distinguishes them:

- `ok=True, to_state=None`: **blocked**, not broken -- a gate isn't approved yet, or
  `TEST-GATEWAY` rejected a plan. Re-running `step`/`run` later, once the blocker is resolved, is
  the expected next action.
- `ok=False, to_state=None`: a **real failure** -- a model failed to parse, tamarin-prover timed
  out, a corpus record is missing required fields. This needs a human to fix the underlying
  thing, not just re-run the pipeline.

## Running a campaign

```bash
# see where a campaign currently is
python3 -m research_bot.orchestration.pipeline.cli status campaign-000-baseline

# run one stage
python3 -m research_bot.orchestration.pipeline.cli step campaign-000-baseline

# run forward to a target state (default: one full cycle, through FEEDBACK)
python3 -m research_bot.orchestration.pipeline.cli run campaign-000-baseline --to CLASSIFY

# approve a gate (the only way GATE1/GATE2 stages ever advance)
python3 -m research_bot.orchestration.pipeline.cli gate campaign-000-baseline gate1 approve --approver "user"
```

`run` stops the moment any stage halts (blocked or failed) -- it never skips a gate or silently
continues past a rejection.

## Manifest fields this pipeline reads

In addition to the existing `campaign_id`/`scope`/`gates`/`tool_pins` fields (see
`campaigns/README.md`), the pipeline expects:

- `"state"`: the canonical current state name (one of `runner.STATE_SEQUENCE`). Distinct from the
  free-text `"status"` field some older campaigns carry, which is kept as a human-readable note
  and never read by code.
- `"model_files"`: `[{"path": "model/....spthy", "role": "protocol"|"lemmas"}, ...]` -- concrete
  paths `BUILD`/`VALIDATE`/`PROVE` operate on.
- `"corpus_refs"` / `"model_ref"` / `"device_registry_ref"`: unchanged from the existing schema.

## Safety posture (`TEST-GATEWAY` / `EXECUTE`)

`TEST-GATEWAY` is the one stage standing between an approved plan and real hardware. It fails
closed: unknown device, unregistered device, unknown action, missing capture declaration, or a
device currently held by `research_bot/harness/daily_use_lock.py` are all outright rejections,
independent of Gate 2 approval. `EXECUTE` then defaults to a dry run -- it only calls into
`dispatch_table.ALLOWED_ACTIONS` for real when the plan explicitly sets `"live": true`.

## Tests

```bash
python3 -m unittest discover -s research_bot/orchestration/pipeline/tests -v
```

Uses a throwaway campaign directory under a temp dir with a stub 2-state sequence -- no
tamarin-prover, no dbus_next, no hardware required. See `tests/test_runner.py` for the state
machine mechanics and `tests/test_test_gateway.py` for the gateway's rejection behavior.
