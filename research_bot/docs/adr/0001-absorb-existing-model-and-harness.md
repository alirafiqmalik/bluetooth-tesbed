# Absorb the existing SAPIC+ model and Linux harness into the bot design

The research-bot design (`reference-design.md`) describes a generic
model-fragment library (§5.3) and an abstract "approved lab harness" (§8, §9) without naming
concrete implementations. This repo already has both: `model/classic-audio-multipoint.spthy`
(+ `.lemmas.spthy`), hand-built and Tamarin-verified this session, and `code/linux/harness/`
(later moved to `research_bot/harness/`; `recon.py`, `pairing_probe.py`, `btmon_parse.py`),
hand-built and live-validated against real hardware (Sony WH-1000XM4, a Govee bulb) this session.

Decided to absorb rather than build a parallel generic system: `model/` becomes the seed of the
reviewed-fragment library, and the harness becomes *the* approved lab harness that
§8's formal-action-to-harness-action capability mapping is written against. Building a second,
independent harness or re-deriving an already-verified model fragment would be pure duplication,
and the formal-to-lab bridge can only be written concretely against a harness that actually
exists, not a hypothetical one.
