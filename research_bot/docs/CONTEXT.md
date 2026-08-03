# Bluetooth Formal-Model Security Research Bot

The system that plans, builds, formally verifies, and (under human gates) lab-tests Bluetooth
security hypotheses, per `bluetooth_formal_research_bot_revised_design.md`.

## Language

**Model Fragment Library**:
The set of reviewed, reusable SAPIC+ model pieces the bot's constrained model construction
(§5.3) draws from before generating anything new. Seeded by the existing `model/` directory
(`classic-audio-multipoint.spthy` + `.lemmas.spthy`), per ADR-0001.
_Avoid_: model repo, template store

**Lab Harness**:
The concrete, approved hardware-and-code path used to run Gate-2-authorized experiments (§8,
§9). *Is* `research_bot/harness/` (`recon.py`, `pairing_probe.py`, `btmon_parse.py`) plus the
Intel AX201 + BlueZ host and the rooted Pixel 7a, per ADR-0001 — not a hypothetical or
to-be-built system.
_Avoid_: test rig, lab setup (too vague — always name the concrete harness)

**Classic Bluetooth Multipoint**:
The first-release scope (ADR-0003): BR/EDR MPMD/MPSD multi-device connection behavior per MPS
1.0, exactly the scenario `model/classic-audio-multipoint.spthy` covers — not BR/EDR pairing in
general, and not LE. This is the final goal of the design session, not just an example area.
_Avoid_: BR/EDR pairing (too broad — this scope is multipoint specifically, not pairing generally)

**Pause Trigger Mode**:
How the dual-source arbitration harness sets off the pause behavior under test. Two supported
modes, not an either/or choice: **real-media** (actual audio playback + a real OS media-session
pause via MPRIS/`playerctl` on Linux, TBD mechanism on the Pixel — see to-do below) exercises the
full real path a user would trigger; **direct-avdtp** (issuing AVDTP Suspend directly via
BlueZ's transport API, no real audio) is faster/more deterministic but only exercises the
wire-level consequence, not the real trigger path.
_Avoid_: pause mode, trigger type (use the two named values above)

**TO-DO — Pixel pause mechanism**: how `real-media` mode triggers a pause on the rooted Pixel
via adb (media-session dispatch vs. the UI-tap-and-screenshot approach used manually earlier
this session) is not yet decided. Deferred.

**Single-Operator Mode**:
This is a solo research project, not a team. Gate 1 (model/research approval, §10) and Gate 2
(experiment authorization, §10) are both approved by the same person — the user — rather than
distinct reviewer/authorizer roles. The two-gate *structure* (a deliberate pause point before
model construction, and another before any live device interaction) is kept even though the
*people* are the same, since the gates are about forcing a deliberate human checkpoint, not
about separation of duties.
_Avoid_: reviewer, authorizer (as if distinct people — name the gate instead: "Gate 1
approval", "Gate 2 approval")

**Registered Device**:
A device the user has explicitly confirmed ownership/authorization for, eligible for Gate-2
lab experiments per §9.1's device registry. Currently: Sony WH-1000XM4, Samsung Galaxy Tab S8+,
Samsung Galaxy S24+ (targets), plus the two harness hosts (rooted Pixel 7a, the Intel
AX201/BlueZ laptop). The Galaxy Buds2 Pro were mentioned as available but not yet
ownership-confirmed in the same explicit way — treat as not-yet-registered until confirmed.
_Avoid_: test device, target (too vague — "registered" is the operative word; an unregistered
device is explicitly out of scope for lab experiments per §2's hard exclusions)

**Validation-only device**:
A device used only to prove a harness code path works (e.g. the Govee smart bulb, used earlier
this session to validate the LE/SMP parser), explicitly NOT in the device registry and not a
subject of any research finding. Kept separate so a convenience/opportunity test never gets
conflated with an authorized experiment.
_Avoid_: test device (collides with "Registered Device" — always distinguish which one)

**research_bot/**:
New top-level directory holding the bot's orchestration code: model-planning agent, corpus,
ModelPlan schemas, deterministic test gateway, state machine, campaign store. Sibling of
`model/`, `code/`, `specs/`, not nested under `code/` (which keeps its existing, narrower
"capture and decoding tools" meaning). See ADR-0002.
_Avoid_: bot/, agent/ (use the directory name itself as the term)
