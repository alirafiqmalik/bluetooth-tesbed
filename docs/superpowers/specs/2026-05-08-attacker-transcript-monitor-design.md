# Attacker transcript monitor — design

**Date:** 2026-05-08
**Scope:** A runnable experiment script `experiments/monitor.py` that builds a
2-central + 1-headphone Mode 0 testbed, runs a full multipoint timeline, and
records the attacker's view of every frame and crypto event into
`.results/<run>/` as both structured JSONL and a human-readable transcript.

## Goals

- Single command to reproduce a multipoint Bluetooth scenario and capture
  everything an attacker on the link can see.
- Outputs are organised per run, with both machine-readable and
  human-readable artifacts.
- Crypto operations are surfaced symbolically (e.g. `ECDH`, `E0`,
  `LK_linux↔headphone`) rather than as raw bytes only.
- Built additively on top of the existing `AttackerLink` and `EventLog` —
  no breaking changes to the testbed core.

## Non-goals

- Over-the-air RF sniffing. The attacker is the in-stack `AttackerLink`;
  it sees what bumble sees at the HCI boundary on the central side.
- Real hardware (Mode 1 / Mode 2). Mode 0 only. The same `AttackerLink`
  API exists in Mode 1, so the recorder ports without changes when
  hardware is added.
- Modifying node names in `bth.scenarios.defaults`. We build a custom
  2-central testbed locally inside `experiments/monitor.py`.

## Topology

Three nodes on a shared `AttackerLink` (Mode 0):

| Name        | Role       | BD_ADDR             | Profiles            |
|-------------|------------|---------------------|---------------------|
| `headphone` | Peripheral | `F0:F0:F0:F0:F0:01` | A2DP, AVRCP, HFP    |
| `linux`     | Central    | `F0:F0:F0:F0:F0:10` | A2DP, AVRCP         |
| `android`   | Central    | `F0:F0:F0:F0:F0:11` | A2DP, AVRCP, HFP    |

Peripheral runs `CommonConsumerPolicy`. The builder lives inline in
`experiments/monitor.py` and returns the standard `Testbed` dataclass so
existing timeline helpers work unchanged.

## Scenario timeline

Run by `monitor.py` after wiring the recorder:

1. `pair_all()` — pair both centrals with the headphone.
2. `connect(linux)` — first central becomes active.
3. `connect(android)` — second central joins; multipoint policy applies.
4. `a2dp_start(linux)` — A2DP stream from `linux`.
5. `hfp_call(android, direction="MO")` — outgoing call on `android`.
   This step is itself the handover trigger: `multipoint_policy` shifts
   focus from `linux` to `android` because of call activity. The
   recorder logs the resulting policy decision and any A2DP suspend on
   `linux` as ordinary events.

## Output layout

Repo-root `.results/`. Each run gets a UTC-timestamped subdirectory so
reruns do not clobber prior results:

```
.results/
  2026-05-08T14-23-05/
    headphone.btsnoop      # existing — per-node HCI capture (Wireshark)
    linux.btsnoop          # existing
    android.btsnoop        # existing
    events.jsonl           # existing — structured testbed events
    transcript.jsonl       # NEW — attacker's per-frame + crypto view
    transcript.txt         # NEW — human-readable rendering of transcript.jsonl
    summary.txt            # NEW — short run summary
```

`transcript.jsonl` is the source of truth. `transcript.txt` and
`summary.txt` are rendered from it at the end of the run, so the
renderer can be re-run or tweaked without re-executing the experiment.

## Components

### `bth.observability.transcript.TranscriptRecorder` (new)

Module: `src/bth/observability/transcript.py`.

Responsibilities:

- Subscribe to `AttackerLink` frames via `link.tap(acl(), self.on_frame)`.
- Subscribe to `EventLog` records via `event_log.subscribe(self.on_event)`.
- Translate BD_ADDRs to node names using a `name_by_addr` mapping
  passed in by the caller.
- Emit one record per frame and one record per relevant event into
  `transcript.jsonl`, all keyed by `(t_ms, seq)` from the shared clock
  so ordering is monotonic across both streams.
- On `close()`: flush JSONL, then render `transcript.txt` and
  `summary.txt`.

Public surface:

```python
class TranscriptRecorder:
    def __init__(self, work_dir: Path, link: AttackerLink,
                 event_log: EventLog, name_by_addr: dict[str, str]) -> None: ...
    def on_frame(self, frame: DecodedFrame) -> None: ...
    def on_event(self, record: dict) -> None: ...
    def close(self) -> None: ...
```

### `EventLog.subscribe` (additive change)

`src/bth/observability/event_log.py` gains:

```python
def subscribe(self, callback: Callable[[dict], None]) -> None: ...
```

Called for every record on `emit()`. Non-breaking: existing callers are
unaffected. Subscribers run synchronously after the record is appended.

### `experiments/monitor.py` (new)

Single async `main()`:

1. Create `.results/<UTC-timestamp>/` as `work_dir`.
2. Build the 2-central testbed via a local `_build_testbed(work_dir)`
   helper that mirrors `build_default_testbed` minus `phone2` and with
   `laptop1`/`phone` renamed to `linux`/`android`.
3. Construct `TranscriptRecorder(work_dir, tb.link, tb.event_log, name_by_addr)`
   and wire its subscriptions.
4. Run the timeline (steps 1–6 above).
5. `recorder.close()`.
6. `await tb.shutdown()`.
7. Print the run directory path.

Entrypoint: `python experiments/monitor.py`.

## Record schemas

### `transcript.jsonl` — frame record

```json
{
  "t_ms": 120, "seq": 47, "kind": "frame",
  "sender": "linux", "receiver": "headphone",
  "layer": "L2CAP", "direction": "tx",
  "encrypted": true, "decrypted_by_attacker": true,
  "l2cap": {"cid": "0x0040", "psm": "AVDTP"},
  "payload_summary": "AVDTP START cmd",
  "payload_hex": "021140...",
  "crypto": {"alg": "E0", "key_ref": "LK_linux<->headphone"}
}
```

Inapplicable fields are omitted (no nulls). `sender` / `receiver` are
node names derived from the frame's source/dest BD_ADDR.

### `transcript.jsonl` — crypto/control record

```json
{
  "t_ms": 88, "seq": 31, "kind": "crypto.key_exchange",
  "alg": "ECDH", "parties": ["linux", "headphone"],
  "produces": "LK_linux<->headphone"
}
```

Recognised crypto kinds:

- `crypto.pairing_start`
- `crypto.key_exchange`
- `crypto.pairing_complete`
- `crypto.encryption_enabled`
- `crypto.threat_violation`

Other event kinds (`scenario.*`) are also recorded as control records
so the rendered transcript can show timeline markers.

### `transcript.txt` — rendering

```
# Bluetooth attacker transcript — run 2026-05-08T14-23-05
# scenario: pair_all, connect(linux), connect(android), a2dp_start(linux), hfp_call(android, MO), handover

[t=   0ms #000]  *  scenario.start
[t=  12ms #001]  linux     ──▶ headphone  PAIR_REQ      {io=NoIO, oob=no, mitm=no}
[t=  45ms #002]  headphone ──▶ linux      PAIR_RSP      {io=NoIO}
[t=  88ms #003]  *  KEY_EXCHANGE(ECDH)    parties=[linux, headphone]  ⇒ LK_linux↔headphone
[t=  92ms #004]  linux     ──▶ headphone  ENCRYPT_START [E0 / LK_linux↔headphone]
[t= 120ms #005]  linux     ──▶ headphone  L2CAP cid=0x0040 ENC{ AVDTP START } 🔓decrypted
[t= 410ms #006]  android   ──▶ headphone  PAIR_REQ      {io=KeyboardDisplay, mitm=yes}
[t=2300ms #042]  *  scenario.handover     focus: linux → android
[t=2350ms #043]  android   ──▶ headphone  L2CAP cid=0x0041 ENC{ HFP +CIEV } 🔓decrypted
```

Symbols:

- `──▶` direction (sender → receiver)
- `*` non-frame events (scenario markers, crypto)
- `ENC{ … }` encrypted payload; contents shown if attacker decrypted it
- `🔓decrypted` flag when the attacker held the key
- `⇒` derives/produces (key material)

### `summary.txt`

Plain text, fixed-width fields:

- Run id, scenario name, start/end timestamps, total wall time.
- Frames seen, by direction (tx/rx) and by central.
- Pairings completed, with IO capabilities used.
- Established link keys (symbolic refs only — no key material).
- Encryption upgrades observed.
- Any `threat_model.violation` events (must be zero for a clean run).

## Testing

Three additions:

1. `tests/observability/test_transcript_recorder.py` — unit test:
   feed a synthetic `DecodedFrame` and a synthetic event record;
   assert exactly one JSONL line per input with correct
   sender/receiver/crypto fields and monotonic `(t_ms, seq)`.
2. `tests/observability/test_transcript_render.py` — unit test:
   given a known `transcript.jsonl`, the rendered `transcript.txt`
   matches a golden string fixture.
3. `tests/integration/test_monitor_smoke.py` — smoke test:
   import and run `experiments.monitor.main(work_dir=tmp_path)`,
   assert all four output files exist and `summary.txt` reports zero
   threat violations.

`experiments/monitor.py` itself is a runnable example; the smoke test
covers it via `main()`.

## Risks / open questions

- The exact set of fields available on `DecodedFrame` (e.g. is L2CAP CID
  always populated, is encryption status always known) needs to be
  re-verified against `bth.link.decoders` during implementation. The
  recorder must degrade gracefully — emit fewer fields rather than
  crash — when fields are missing.
- `EventLog.subscribe` runs synchronously; a slow subscriber will slow
  the testbed. The recorder's `on_event` is pure dict→dict + one
  buffered file write, which is fine for Mode 0.
- `payload_summary` for AVDTP/HFP/RFCOMM relies on whatever decoder
  layer the existing testbed already runs. If a layer has no decoder,
  the summary falls back to the layer name + first byte.
- `CommonConsumerPolicy` / `multipoint_policy` may key off node names
  internally. If they assume `laptop1`/`phone`/`phone2`, renaming to
  `linux`/`android` will surface that during implementation; the fix
  is either to keep the canonical names internally and alias them only
  in the transcript, or to thread the names through the policy
  constructors. Decision deferred to the implementation step.
