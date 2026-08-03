# Formal-to-lab capability mapping — Classic Bluetooth Multipoint

Required by design §8 before any lemma may proceed to Gate 2. One row per lemma in
`model/classic-audio-multipoint.lemmas.spthy`, plus the single-device pairing checks. Per §8:
"If a formal action cannot be mapped to a permitted harness action, classify it as `formal-only`
or `not-lab-observable`; do not substitute a stronger real-world capability."

## Lemma-level mapping

| Lemma | Formal action | Harness action | Expected observable signal | Status |
|---|---|---|---|---|
| `sanity_compliant_pause_suspend_stay_open_then_resume` | Pause -> Suspend -> stay Open -> resume Streaming | Dual-source harness (build item, see below), `direct-avdtp` or `real-media` mode, pause Source A then resume it | `btmon`: `AVDTP Suspend` then later `AVDTP Start` on Source A's ACL, no `Close`/`Abort`/disconnect in between | `formal-action-mapped`, harness build pending |
| `sanity_cross_source_reactivation_reachable` | After A suspends, headphones sends unsolicited Start to B | Dual-source harness, pause Source A, watch Source B's capture for an unsolicited `AVDTP Start` | `btmon` on B's side: `AVDTP Start` received with no prior `avrcp-start`/user action on B | `formal-action-mapped`, harness build pending |
| `symptom_acl_teardown_without_avdtp_close` (**the reported bug**) | ACL disconnect on A with no preceding `AvdtpState(...,'idle')` | Dual-source harness, pause Source A, watch for ACL drop | `btmon` on A's side: `HCI Disconnect`/`Disconnection Complete` with no preceding `AVDTP Close`/`Abort` | `formal-action-mapped`, harness build pending — **highest-priority experiment, this is the original reported symptom** |
| `symptom_repeated_disconnect_reconnect_cycles` | >=2 ACL disconnects for the same source across one session | Dual-source harness, repeat the pause/play cycle N times in one session | `btmon`: >=2 `Disconnection Complete` + `Connection Complete` pairs for the same address | `formal-action-mapped`, harness build pending |
| `consistency_both_sources_streaming_unordered` (**the structural no-arbitration-check finding**) | Both sources simultaneously in `AvdtpState(...,'streaming')` | Dual-source harness: connect+start A, then connect+start B without pausing A | `btmon` on both captures: both show `AVDTP Start` accepted with no intervening Suspend/Close on either | `formal-action-mapped`, harness build pending |
| `consistency_session_mixup_naive` | Same principal, two concurrent sessions, different fresh session ids (benign per model assumption A8) | — | — | `not-lab-observable` — this is a formal over-approximation artifact of unbounded replication, not a distinct real phenomenon; subsumed by the repeated-cycles experiment above |
| `consistency_session_mixup_no_legitimate_session` | Dolev-Yao adversary drives a session with no real `ConnectAttempt` | — | — | `formal-only` — depends on model assumption A1 (no authentication modeled); a real BR/EDR ACL session is bound to an actual paging/connection event that can't be forged the way an unauthenticated symbolic message can. Recorded as a model-level artifact, not evidence of a reproducible real gap (per the original lemma-analysis agent's own caveat) |

## Single-device pairing-security checks (already harness-mapped, already validated)

| Property | Harness action | Status |
|---|---|---|
| Association model (Just Works / Numeric Comparison / Passkey Entry) | `pairing_probe.py` + `btmon_parse.py` | `lab-observed` — validated against real WH-1000XM4 (Just Works) |
| Encryption key size (KNOB-relevant) | same | `lab-observed` — XM4: 16 bytes / 128-bit |
| Link key authentication status | same | `lab-observed` — XM4: unauthenticated, P-192 |

## Required build item: dual-source arbitration harness

**In progress.** Extends `code/linux/harness/` to orchestrate **two simultaneous sources**
(laptop + Pixel) connected to one sink (a registered headphone target), with two pause-trigger
modes (see `design_plan/CONTEXT.md` "Pause Trigger Mode"):

- `real-media` (Linux side: **built and D-Bus-layer validated**, `media_source.py` +
  `multipoint_probe.py`): real audio playback (self-contained synthetic tone, no file
  dependency) + a real MPRIS-bridged AVRCP pause via BlueZ's `mpris-proxy`. Not yet validated
  against real connected hardware -- see `code/linux/harness/README.md`. Pixel-side mechanism
  is still an open to-do; the Pixel plays the second-source role passively for now.
- `direct-avdtp`: issue AVDTP Suspend directly via BlueZ's media/transport D-Bus API on the
  laptop side. Not yet designed on either host -- deferred behind `real-media`, since
  `mpris-proxy` turned out to be the natural, already-shipped mechanism for the real path.

Both hosts need simultaneous `btmon`(Linux)/`btsnoop`(Android) capture, correlated by wall-clock
timestamp, matching the original `.temp/capture-analysis-checklist.md` guidance written before
any of this tooling existed. `multipoint_probe.py trigger` already logs the exact wall-clock
timestamp of each pause/resume for this correlation.
