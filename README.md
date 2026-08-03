# Bluetooth multipoint research workspace

This workspace records and analyzes Bluetooth audio switching failures.

## Directory layout

- `code/`: Capture and decoding tools.
- `code/android/`: Android setup and btsnooz conversion.
- `code/linux/`: Linux capture instructions.
- `code/linux/harness/`: BlueZ D-Bus recon and pairing-security-probe harness (see its README).
- `code/mac/`: macOS capture instructions.
- `specs/`: Official Bluetooth SIG specifications, grouped by abbreviation.
- `model/`: SAPIC+ protocol and state-machine models (Tamarin-verified), and the seed of the
  research bot's model-fragment library.
- `research_bot/`: Bluetooth formal-model security research bot — orchestration, corpus,
  ModelPlan schemas, deterministic test gateway, campaign store. See `design_plan/`.
- `design_plan/`: Design docs, domain glossary (`CONTEXT.md`), and ADRs for `research_bot/`.
- `logs/`: Bugreports, HCI captures, and generated capture sessions.
- `.temp/`: Working notes derived from the specifications.

Read [the Android runbook](code/android/README.md) before a phone or tablet capture.

Run the harness from the workspace root:

```bash
python3 code/bt_harness.py --help
```

Run the tests:

```bash
python3 -m unittest discover -s code/tests -v
```
