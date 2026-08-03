# Bluetooth multipoint research workspace

This workspace records and analyzes Bluetooth audio switching failures.

## Directory layout

- `capture-tools/`: Capture and decoding tools for the original bug-diagnosis workflow.
- `capture-tools/android/`: Android setup and btsnooz conversion.
- `capture-tools/linux/`: Linux capture instructions.
- `capture-tools/mac/`: macOS capture instructions.
- `specs/`: Official Bluetooth SIG specifications, grouped by abbreviation.
- `model/`: SAPIC+ protocol and state-machine models (Tamarin-verified), and the seed of the
  research bot's model-fragment library.
- `research-notes/`: Permanent research findings (protocol/scenario notes, CVE research, threat
  models, reference papers) — not scratch, load-bearing content referenced elsewhere.
- `research_bot/`: Bluetooth formal-model security research bot.
  - `research_bot/docs/`: design docs, domain glossary (`CONTEXT.md`), ADRs, revised plan, open
    questions, reference design.
  - `research_bot/harness/`: BlueZ D-Bus recon, pairing-security-probe, and dual-source
    arbitration lab harness (see its README) — the approved, live-hardware-tested code path.
  - `research_bot/corpus/`: known-attack catalog records.
  - `research_bot/gateway/`: device registry and formal-to-lab capability mapping.
  - `research_bot/model_plans/`: ModelPlan records for each SAPIC+ model.
  - `research_bot/orchestration/`: state-machine scope and the pipeline implementation
    (`orchestration/pipeline/`) that drives a campaign through it — see
    `research_bot/orchestration/pipeline/README.md`.
  - `research_bot/templates/`: approved SAPIC+ modeling templates (empty until a second model
    exists to generalize from).
- `campaigns/`: per-run evidence store (manifest, model-plan, proofs, tests, results, audit log).
- `logs/`: Bugreports, HCI captures, and generated capture sessions.
- `.temp/`: true scratch space only (regenerable spec-text extracts, download pages).

Read [the Android runbook](capture-tools/android/README.md) before a phone or tablet capture.

Run the harness from the workspace root:

```bash
python3 capture-tools/bt_harness.py --help
```

Run the tests:

```bash
python3 -m unittest discover -s capture-tools/tests -v
```
