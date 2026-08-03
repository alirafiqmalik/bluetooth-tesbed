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

**Linux side built and validated against real hardware (Sony WH-1000XM4)**, both pause-trigger
modes (see `research_bot/docs/CONTEXT.md` "Pause Trigger Mode"):

- `direct-avdtp` (`research_bot/harness/a2dp_source.py`): a from-scratch A2DP SOURCE role
  registered directly against `org.bluez.Media1`/`MediaEndpoint1`/`MediaTransport1` -- built to
  bypass this machine's PipeWire/WirePlumber entirely (its only display seat was owned by a
  different login session, so the normal desktop audio stack never got offered BT audio
  routing; see the ADRs and git history for the full diagnosis chain: seat/session split ->
  competing WirePlumber instance winning AVDTP negotiation over our endpoint -> a
  dbus_next exact-signature-match bug that made `SetConfiguration` register as `"oay"` when the
  real bluetoothd 5.87 runtime actually calls it with the newer dict-based `"a{sv}"` shape).
  Real SBC encoding via ffmpeg's native encoder, RTP + A2DP media-packet-header framing,
  empirically-measured frame length. **`--pause-after N` triggers a real `MediaTransport1.
  Release()`, confirmed via live capture to produce an actual `AVDTP: Suspend (0x09) Command /
  Response Accept` on the wire** -- not simulated, the genuine wire event the model's lemmas
  are about.
- `real-media` (`media_source.py` + `multipoint_probe.py`): real audio playback + a real
  MPRIS-bridged AVRCP pause via BlueZ's `mpris-proxy`. Validated at the D-Bus/MPRIS layer;
  not yet re-validated against real hardware after the PipeWire-bypass work above (that work
  targeted `direct-avdtp` specifically, since it doesn't depend on PipeWire at all).

Pixel-side triggering (either mode) remains an open to-do -- the Pixel plays the second-source
role passively for now (connected and streaming via its own normal UI). Both hosts need
simultaneous `btmon`(Linux)/`btsnoop`(Android) capture, correlated by wall-clock timestamp,
matching the original `research-notes/capture-analysis-checklist.md` guidance. Both Linux-side trigger
paths already log the exact wall-clock timestamp of each action for this correlation.

`a2dp_source.py --observe-after` adds passive post-Suspend observation (stays connected,
watches for an unprompted disconnect rather than forcing one). **Live-run against the real
XM4 via `keepalive_monitor.py`** (see below): **6/6 cycles clean (`acl_survived_suspend`)** --
a real Suspend, held for a 30s observation window, produced no unprompted disconnect in any
trial. This is a real single-source baseline result, not yet the two-source arbitration test:
it confirms the compliant path (matching `sanity_compliant_pause_suspend_stay_open_then_resume`)
is what actually happens with only one source connected. It does not yet test the arbitration
lemmas, which need a genuine second source -- still the Pixel-side to-do.

### `keepalive_monitor.py` -- continuous keep-alive + live monitor

Repeatedly runs `a2dp_source.py serve ... --pause-after ... --observe-after ...` cycles
indefinitely against a registered target, both preventing the XM4's idle auto-power-off (real
activity keeps it from timing out) and producing a continuous, structured JSONL log of every
cycle's outcome -- each cycle *is* a live trial of the single-source precursor experiment, so
this produces an accumulating dataset rather than one-off tests. Flags a cycle as
`UNPROMPTED_DISCONNECT_OBSERVED` (the reported-bug-matching signal) the moment one actually
occurs.

```
python3 keepalive_monitor.py AC:80:0A:2E:43:60 --log /tmp/xm4_monitor.jsonl \
    --stream-seconds 45 --pause-after 15 --observe-after 30 --gap 3 &
tail -f /tmp/xm4_monitor.jsonl   # watch live
```
