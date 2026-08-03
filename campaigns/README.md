# Campaigns

Per-run evidence store (design §12), sibling of `logs/` (both are runtime output, not source —
`research_bot/` is the code, this is what running it produces). See
`research_bot/orchestration/state-machine-v1.md` for the v1 (single-operator, non-hash-chained)
implementation of this store.

## Naming

`campaigns/<slug>/`, e.g. `campaigns/campaign-000-baseline/`. No strict date-prefix requirement
yet — revisit if campaign volume ever makes chronological sorting necessary.

## Structure (per campaign, per §12)

```
campaigns/<slug>/
  manifest.json       scope, gates, budgets, status, tool pins
  model-plan/         pointer to the research_bot/model_plans/ entry used
  corpus-snapshot/     pointer to the research_bot/corpus/ entries used
  models/             pointer to the model/ files used, with hashes
  proofs/              tamarin-prover output/logs for this campaign's run
  tests/               (empty until Gate 2 -- no lab experiment run yet)
  results/             (empty until Gate 2)
  regressions/         (empty -- no known-attack regression fixtures reproduced yet)
  audit/log.jsonl      append-only transition log
```

`campaign-000-baseline/` retroactively documents this session's already-completed work (the
model, the 7 lemmas, the corpus seed) so the store has one real, non-empty example rather than
only an empty scaffold.
