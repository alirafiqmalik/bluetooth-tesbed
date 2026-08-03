# Linux BlueZ recon / pairing-security harness

Talks to `bluetoothd` directly over D-Bus (via `dbus-next`, pure Python, no
native build) instead of scripting the `bluetoothctl` CLI. We tried the CLI
approach first this session and hit real, repeated failures: ANSI escape
codes break naive output parsing, backgrounding it in an interactive shell
can leave the process job-control-stopped without warning, and there is no
reliable way to tell when an async operation like pairing has actually
finished versus just been requested. D-Bus calls are awaitable and don't
have any of these problems.

`dbus-python` (the more common binding) turned out not to be installed on
this machine -- what `import dbus` picked up was an unrelated stray
namespace directory from `python-pyqt5` that happened to shadow the name.
`dbus-next` avoided that whole problem and needs no system package or
sudo to install.

## Setup

```
python3 -m venv .venv      # from the repo root
.venv/bin/pip install dbus-next
```

btmon needs root (`CAP_NET_ADMIN`) to open the HCI monitor socket, and
`pairing_probe.py` does not escalate privileges itself -- start it
yourself, in a separate terminal, before running the probe:

```
sudo btmon -w /path/to/capture.snoop
sudo chmod a+r /path/to/capture.snoop    # so this venv can read it back
```

## Tools

### `recon.py` -- discovery

```
.venv/bin/python3 research_bot/harness/recon.py --seconds 20 --json devices.json
```

Runs BlueZ discovery (BR/EDR inquiry + LE scan together) for the given
window, then lists every device BlueZ knows about: address, name, RSSI,
paired/bonded/connected state, and any UUIDs already resolved. `[PBC]`
flags in the printed table mean Paired / Bonded / Connected.

Known gap: RSSI often comes back `n/a` for devices already cached from a
prior scan, since BlueZ doesn't always refresh it without a fresh
advertisement in the current window. Not chased down yet -- doesn't block
anything else here.

### `pairing_probe.py` -- pairing security-parameter capture

```
.venv/bin/python3 research_bot/harness/pairing_probe.py AC:80:0A:2E:43:60 \
    --snoop-file /path/to/capture.snoop \
    --json report.json
```

Formalizes the manual procedure validated against a real Sony WH-1000XM4
pairing earlier in this research:

1. Registers our own pairing agent (`KeyboardDisplay` capability by
   default -- the most capable common choice, so whatever association
   model results reflects the *target's* capability, not a downgrade
   caused by presenting a weak one ourselves).
2. By default (`--no-fresh` to disable) removes any existing bond first,
   so the pairing is a real fresh negotiation, not a cached result.
3. Waits for the device to be discoverable if it isn't already known.
4. Calls `Pair()` and waits for it to actually resolve (success or
   error) -- no more guessing with `sleep N`.
5. Re-reads the live btmon capture and parses out what was *actually*
   negotiated over the air, via `btmon_parse.py`.

Works for both BR/EDR (SSP) and LE (SMP) targets; the report has separate
`bredr` and `le` sections since a dual-mode device can behave differently
on each transport.

### `btmon_parse.py` -- the actual security-parameter extraction

Standalone, testable independent of live hardware -- point it at any
`btmon -r`-decoded capture text. Extracts, per transport:

- IO capability declared by each side, and the resulting association
  model (Just Works / Numeric Comparison / Passkey Entry), derived from
  the Core Spec's IO-capability mapping table with the "NoInputNoOutput
  on either side forces Just Works" override applied first.
- BR/EDR: link key type (authenticated vs. unauthenticated,
  P-192 vs P-256), and the negotiated encryption key size in bytes (the
  KNOB-relevant parameter).
- LE: `Authentication requirement` flags (Bonding / MITM / SC /
  Keypresses / CT2), max encryption key size offered, and the pairing
  failure reason if the exchange didn't complete.

Matches on the HCI/SMP **opcode**, not the English event name -- btmon
truncates long event names in its header column for alignment (e.g. "IO
Capability Req.." for the Reply command), which silently breaks
substring matching on the full name. Opcodes are never truncated.

Validated against two real, live captures during this session, both
cross-checked by hand against the raw btmon text before being trusted:

- **Sony WH-1000XM4** (BR/EDR): `DisplayYesNo` (us) vs `NoInputNoOutput`
  (XM4) -> correctly resolved to Just Works; link key type
  `Unauthenticated Combination key from P-192`; encryption key size 16
  bytes (128-bit, no downgrade).
- **Govee smart-bulb** (LE, `EB:6A:45:C6:41:75`, used only as a
  low-stakes validation target of opportunity -- not one of the three
  actual research devices): our `Pairing Request` (`KeyboardDisplay`,
  `Bonding, MITM, SC, No Keypresses, CT2`, max key size 16) correctly
  extracted; device sent `Pairing Failed` (`Unspecified reason`) with no
  `Pairing Response` at all -- it rejected the pairing outright rather
  than negotiating, which the parser correctly represents as an
  incomplete/failed exchange rather than guessing at a result.

### `media_source.py` + `multipoint_probe.py` -- real-media pause trigger (dual-source build, Linux side)

Part of the dual-source multipoint arbitration harness required by
`research_bot/gateway/capability-mapping.md`. `media_source.py` plays a real, self-contained
audio signal (a synthetic 440Hz tone via mpv's `lavfi` demuxer -- no audio-file dependency) and
exposes a minimal `org.mpris.MediaPlayer2.Player` D-Bus service backed by mpv's JSON IPC socket,
so BlueZ's own `mpris-proxy` tool (ships with BlueZ, already present at `/usr/bin/mpris-proxy`)
has something real to bridge into `org.bluez.MediaPlayer1` -- i.e. a real AVRCP-Target-side
playback-status report, not just PCM data starting/stopping. `multipoint_probe.py` connects to
an already-paired target (bringing up the A2DP profile and the PipeWire/WirePlumber audio-sink
node), and its `trigger` command calls the MPRIS service's actual `Pause()`/`Play()` **D-Bus
methods** -- not mpv's IPC socket directly -- because only those emit the `PropertiesChanged`
signal `mpris-proxy` listens for. An earlier draft of `trigger` called mpv's IPC directly and
would have silently never reached AVRCP at all; caught and fixed before any live test.

**Validated so far** (D-Bus/MPRIS layer only, no BT hardware connected during this test): the
MPRIS service comes up cleanly with a full property set, `trigger pause`/`trigger resume` calls
correctly flip `PlaybackStatus` between `Playing`/`Paused` with each wall-clock timestamp
logged. **Not yet validated**: the actual `mpris-proxy` bridge to a real connected headphone
target, and the resulting AVDTP-level consequence over the air -- blocked on a registered target
(XM4, Buds2 Pro) being in range. This is the immediate next step once hardware is available.

Usage:
```
python3 multipoint_probe.py connect AC:80:0A:2E:43:60   # bring up A2DP, select as audio sink
python3 media_source.py serve --socket /tmp/mp.sock &   # start real audio + MPRIS service
mpris-proxy &                                            # bridge MPRIS -> BlueZ AVRCP
python3 multipoint_probe.py trigger pause                # the actual experiment trigger
```

**Pixel-side trigger mechanism is a known, deliberately deferred to-do** (see
`research_bot/docs/CONTEXT.md`) -- for now, the Pixel plays the "second source" role passively
(connected and playing via its own normal UI), while this Linux-side trigger is the one under
test.

### `a2dp_source.py` -- direct-avdtp pause trigger (dual-source build, Linux side)

The other pause-trigger mode, and the one that ended up fully validated against real hardware
(Sony WH-1000XM4). Built after discovering this machine's PipeWire/WirePlumber never gets
offered Bluetooth audio routing at all (its only display seat is owned by a different login
session -- see `research_bot/docs/adr/` and the capability-mapping doc for the full diagnosis
chain), so it registers a real A2DP SOURCE endpoint directly against BlueZ's `org.bluez.Media1`/
`MediaEndpoint1`/`MediaTransport1`, bypassing the desktop audio stack entirely: real SBC encoding
via ffmpeg's native encoder, RTP + A2DP media-packet-header framing, and empirically-measured
SBC frame length (measured from the live encoder output rather than computed from the frame-size
formula by hand, since a hand-derived check didn't reconcile cleanly against this ffmpeg build's
actual output).

Two real bugs were found and fixed while getting this working, both worth knowing if this code
is touched again:
- **A competing endpoint registration**: bluetoothd was negotiating AVDTP successfully but
  against a *different* already-registered `MediaEndpoint1` from another session's WirePlumber
  instance (traced by D-Bus sender to its PID) -- not ours. That session's WirePlumber had to be
  stopped for our endpoint to be selected at all.
- **A dbus_next signature mismatch**: `SetConfiguration` was registered with signature `"oay"`
  (object + raw byte array), matching bluez's own `test/example-endpoint` reference script --
  but this installed bluetoothd (5.87) actually calls it with the newer dict-based `"a{sv}"`
  shape from `org.bluez.MediaEndpoint.rst`. dbus_next's message dispatch matches on the *exact*
  (interface, member, signature) triple, so the mismatch surfaced as bluetoothd logging
  `"Endpoint replied with an error: org.freedesktop.DBus.Error.UnknownMethod"` -- which reads
  like a missing method, not a signature mismatch, and was diagnosed by checking dbus_next's own
  message-bus source for where it generates that exact error string.

```
python3 a2dp_source.py serve AC:80:0A:2E:43:60 --duration 60
python3 a2dp_source.py serve AC:80:0A:2E:43:60 --duration 60 --pause-after 8   # the experiment trigger
```

`--pause-after N` streams for N seconds then calls `MediaTransport1.Release()`, which is
confirmed (via live capture) to produce a real `AVDTP: Suspend (0x09) Command / Response
Accept` on the wire -- the actual protocol event the model's lemmas are about, not a simulation
of it.

`--observe-after N` (used with `--pause-after`): after triggering the real Suspend, deliberately
does **not** unregister the endpoint or drop the D-Bus connection -- a source that pauses stays
present (the AVCTP/signaling session persists), so exiting immediately would instead test
"source disappeared entirely," a different and less faithful scenario than the reported bug.
Instead it idles for N seconds, polling `Device1.Connected` once per second, watching for an
*unprompted* disconnect -- the actual reported symptom, as opposed to one we forced. Logs
`{"observation": "acl_dropped", "at_seconds": N}` if it happens, or
`{"observation": "acl_still_up_after_observation_window"}` if the ACL survives the full window.

Compile/logic-tested but not yet live-run end to end: the XM4 auto-powers-off after a period
disconnected/idle (confirmed operationally this session -- see "Known operational constraint"
below), and went offline before this specific run could complete. Ready to run the moment it's
back on:
```
python3 a2dp_source.py serve AC:80:0A:2E:43:60 --duration 90 --pause-after 10 --observe-after 60
```

### Known operational constraint: the XM4 auto-powers-off

Observed repeatedly this session: if left disconnected/idle for a period, the XM4 powers itself
off and stops responding to paging (`br-connection-page-timeout`) or appearing in scans at all.
There's no software workaround from our side -- it needs to be physically turned back on (and
often re-paired, since removing/re-pairing was also needed several times this session after
`bluetoothd` state got confused by rapid test cycles). Budget for this when planning a test
session: don't assume a target that was reachable 10 minutes ago still is.

## What this harness cannot do

Same hardware ceiling established earlier in this research: no raw
LMP-level packet forging (KNOB/BIAS/BLURtooth-style downgrade attacks),
no promiscuous sniffing of a connection between two *other* devices. This
harness only sees traffic for connections *it* is a party to. See
`research-notes.md` for the full writeup of why (Intel AX201 has no
InternalBlue support; same conclusion independently reached for the
Pixel's Broadcom chip).
