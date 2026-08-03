# Open questions — things I couldn't decide, don't know, or need from you

Compiled at the end per your instruction, rather than stopping the grilling session after each
one. Grouped by how they can be resolved.

## Genuine unknowns (I don't have the information)

1. **Licenses acceptable for importing model repositories and paper artifacts** (design §16,
   explicitly flagged there too). This is a preference/legal call, not something I can infer.
2. **Does the Sony WH-1000XM4 use an Airoha chipset?** `research_bot/corpus/attack-001-...json`
   flags this as unverified — it matters for whether that corpus entry is even hypothetically
   applicable to our registered target, versus purely a "similar surface, different mechanism"
   reference point.
3. **Galaxy Buds2 Pro ownership/authorization** — mentioned mid-session but never confirmed the
   explicit way the other three targets were. Currently marked `registered: false` in
   `research_bot/gateway/device-registry.json` by default (safer default, per the design's own
   hard-exclusion policy on unregistered devices) — confirm either way.

## Decisions I made a reasonable default for, but you should sanity-check

4. **What counts as "independent reproduction" for an E5 result**, for a single-operator
   project. My working assumption: re-running the same model/lemma from a fresh `tamarin-prover`
   invocation (not reusing a cached result) counts as reproduction; a genuinely *independent*
   cross-check would mean a second backend (ProVerif/DeepSec) reaching the same verdict, which
   we don't have yet since ProVerif is backend-incompatible with this model. If you want a
   stricter bar (e.g., a second person, or a second tool mandatory before E5), say so.
5. **Galaxy Buds2 Pro default** (see #3) — defaulted to unregistered/excluded rather than
   assuming inclusion. Flip it if wrong.

## Real engineering unknowns, deliberately deferred rather than guessed at

6. **Pixel pause-trigger mechanism (`real-media` mode)** — how to reliably trigger a real
   media-session pause on the rooted Pixel via `adb` (media-session dispatch vs. the manual
   UI-tap-and-screenshot approach used earlier this session). Flagged as a to-do per your
   instruction earlier in this session; still unresolved.
7. **Pixel-side `direct-avdtp` trigger mechanism** — I only scoped the Linux side (BlueZ's
   media/transport D-Bus API). Whether Android's Bluetooth stack exposes an equivalent low-level
   AVDTP Suspend trigger without going through a real media session (and whether that needs
   root, which we have) is undetermined.

## Execution-order choices (your call, not mine)

8. **What to build next**, now that the design itself is settled:
   - (a) the dual-source arbitration harness (highest formal-to-lab value — unlocks 5 of 7
     lemmas, including the original reported symptom),
   - (b) investigate the two Pixel-side to-dos above (blocks (a) from being fully cross-host),
   - (c) a SAPIC+ fragment for `attack-001-airoha-race-chain` as a second model, to start
     generalizing `research_bot/templates/` from more than a sample size of one,
   - (d) probe the two not-yet-tested registered targets (Tab S8+, S24+) with the *existing*
     single-device pairing harness, which needs no new code at all.

   My inclination is (a) then (b), since the original bug reproduction is the whole point of
   this project and (d) can run in parallel any time the devices are in pairing mode — but this
   is genuinely your prioritization call, not something I should decide unilaterally.
