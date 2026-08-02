# Bluetooth Classic Multipoint Testbed — Design

**Date:** 2026-05-01
**Status:** Approved for implementation planning
**Scope:** v1 — framework only (no concrete attacks shipped beyond a no-op baseline)

## 1. Goal

Build a Python testbed for experimenting with **Bluetooth Classic (BR/EDR) multipoint** scenarios — one peripheral connected to multiple central hosts, as in a multipoint headphone connected to a laptop and two phones. The testbed must:

1. Model multipoint behavior with high enough fidelity that experiments translate to real hardware.
2. Use real, spec-compliant Bluetooth implementations (not toy stacks).
3. Provide a cleanly defined attacker API matching a **network-only attacker** threat model: passive monitoring + active block, delay, reorder, replay, forge (within crypto constraints), and reroute.
4. Allow real Bluetooth hardware to be bridged into the testbed for vendor-quirk observation.
5. Make attack feasibility *provable*: if an experiment runs without violating the threat model, the attack is realizable against a network-only attacker.

## 2. Threat model

A single attacker positioned as **the radio between devices**. Capabilities:

- **Passive:** observe every frame on every wire, with full decoder visibility.
- **Active on unencrypted / unauthenticated / non-integrity-protected frames:** drop, delay, reorder, replay, forge, rewrite, reroute.
- **Active on encrypted+authenticated frames:** none. The framework enforces this — calling a forging primitive against a protected frame raises `ThreatModelViolation` unless explicitly opted out for "what-if" experiments.
- **No physical access** to any device. No code on any endpoint.

The attacker is *the* `AttackerLink` instance the testbed runs on; it is not a separate device with its own BD_ADDR. This matches the network-attacker abstraction: omniscient over the medium, powerless over the endpoints.

## 3. Architecture

### 3.1 Foundation

Built on **[bumble](https://github.com/google/bumble)**, Google's Python BR/EDR + LE stack. Bumble is used by Google for compliance testing, supports real HCI controllers, and exposes a programmable in-process radio (`Link`) that is the ideal attacker insertion point.

### 3.2 Default scenario

- **`peripheral`** — multipoint headphone, owns a `MultipointPolicy`
- **`laptop1`** — central
- **`phone`** — central
- **`phone2`** — central

The peripheral's policy permits at most two simultaneous active ACL connections, so one of the three centrals is always paired-but-not-currently-connected. This is the configuration that exercises real multipoint behavior.

### 3.3 Runtime modes

All three modes are configurations of the same testbed; nodes are independently swappable between virtual and real-radio transports.

| Mode | Setup | Attacker primitives | Use |
|---|---|---|---|
| **0 — Fully virtual** | All four nodes are bumble stacks on a single `AttackerLink`. | **Active on every hop.** | Default. All attack-feasibility experiments. |
| **1 — Real peripheral, virtual centrals** | Peripheral is a real headphone over RF. Each virtual central is bound to its own physical BR/EDR USB dongle and pairs to the headphone independently. | Inert (RF segment is opaque). Passive observation via host-side btsnoop and decoded signaling. | Empirically characterize a vendor's multipoint policy; codify into a custom `MultipointPolicy` for use in Mode 0. |
| **2 — Virtual peripheral, real central** | Peripheral runs on a real BR/EDR USB dongle and advertises over RF. A real central (e.g., Android phone) connects to it. | Inert on the RF segment. The virtual peripheral itself can be programmed to misbehave. | "Compromised peripheral" experiments — observe how a real central stack reacts to peripheral misbehavior. Distinct from network-MITM model. |

**Important:** the full network-MITM threat model is exercised only in Mode 0. Modes 1 and 2 are characterization tools.

## 4. Node model

A `Node` wraps a bumble `Device` plus configuration:

- **Identity** — BD_ADDR, device class, EIR, friendly name
- **Profile stack** (signaling-only fidelity, see §5) — SDP, SSP, L2CAP always on; A2DP / AVRCP / HFP per node
- **Role** — peripheral or central
- **Pairing config** — IO capabilities, allowed SSP modes, legacy-pairing allowed (yes/no), known link keys, OOB material
- **Transport** — virtual `Link` (Mode 0/2 default for non-bridged nodes) or a real HCI transport string (`usb:0`, `hci-socket:hci0`, serial, etc.)
- **Peripheral-only** — a `MultipointPolicy` instance

The three v1 centrals start interchangeable except for identity and IO-capability defaults. They can be specialized later if specific stack quirks become interesting.

## 5. Profile fidelity

**Signaling-only.** All signaling protocols are real and spec-compliant: GAP/SDP, SSP/legacy pairing, L2CAP, RFCOMM, AVDTP signaling, AVRCP, HFP AT commands, LMP encryption negotiation. Audio media bytes (A2DP media packets, SCO/eSCO frames) are modeled as **opaque tagged tokens** — small packets that carry routing metadata but no codec payload. Tokens flow through the same channels real audio would, so they can be observed, dropped, replayed, forged, and reordered identically. No SBC/AAC/aptX/LC3/CVSD codec stacks; no real audio I/O; no real-time SCO scheduling.

This covers the protocol-level threat surface (which is what the threat model is about). Promoting media to real audio is a future option only if a specific experiment requires audio-byte-level analysis.

## 6. Pairing & encryption coverage

- **SSP** — all four modes: Numeric Comparison, Just Works, Passkey Entry, OOB.
- **Legacy pairing (pre-2.1, PIN-based)** — in scope, specifically for **SSP→legacy downgrade** experiments. Bumble's legacy support is partial; v1 will need a small, well-scoped extension.
- **Link-key cache** — per-device persistent store keyed by remote BD_ADDR. Per-scenario configurable: *fresh* (no keys), *primed* (already paired), or *partially primed* (paired with some hosts but not others — the relevant case for cross-host link-key-reuse experiments in multipoint).
- **Encryption negotiation** — full visibility into LMP encryption-key-size and feature-mask exchanges. **KNOB-style** experiments are expressible as attacker rewrites of negotiation packets.

## 7. Multipoint policy module

The peripheral owns one `MultipointPolicy` instance. It is the place where firmware-level multipoint decisions live, and it is pluggable.

```python
class MultipointPolicy(ABC):
    max_active: int = 2          # simultaneous ACL connections
    max_paired: int = 8          # remembered-devices list size

    async def on_connection_request(self, central) -> Accept | Reject | DisconnectAndAccept(slot): ...
    async def on_a2dp_start(self, central)           -> Allow | Suspend(other) | Reject:           ...
    async def on_hfp_call(self, central, direction)  -> Allow | PreemptA2dp(other) | Reject:       ...
    async def on_disconnect(self, central)           -> None:                                       ...
    async def on_power_on(self)                      -> ReconnectPlan:                              ...
    async def on_role_switch_request(self, central)  -> Accept | Reject:                            ...
```

**Default — `CommonConsumerPolicy`.** Modeled on widely-observed consumer-headphone behavior:

- Two simultaneous active slots; if a third connects and both are full, evict least-recently-active.
- HFP call from either slot preempts A2DP on the other.
- Last-active host wins for A2DP source contention.
- On power-on, attempt to reconnect to the two most-recently-used paired devices in MRU order.

Custom policies are subclasses. Mode 1 observations of a real headphone can later be encoded as e.g. `Sony1000XM5Policy` for use in Mode 0 experiments.

## 8. Attacker primitive API

The `AttackerLink` exposes a small layered API. Every primitive operates on the live link; they compose.

### 8.1 Passive (always available)

```python
link.tap(predicate, callback)                          # fire-and-forget hook
async for frame in link.observe(predicate): ...        # async iterator over matching frames
link.snapshot()                                        # current pairing/encryption/policy state for all hops
```

### 8.2 Active — frame-level

```python
link.drop(predicate)                                   # block matching frames going forward
link.delay(predicate, ms)                              # hold matching frames, then release
link.reorder(predicate, after=N)                       # buffer; emit after N other frames
link.reroute(predicate, new_dst=node)                  # change destination
link.replay(frame, *, to=None, count=1, after_ms=0)    # re-emit a previously captured frame
link.forge(src, dst, payload, layer)                   # synthesize a new frame from scratch
link.rewrite(predicate, mutator)                       # apply a mutator to the frame body
```

### 8.3 Predicate language (decoder-aware)

Predicates match on decoded fields, not raw bytes:

```python
peripheral.to(phone).l2cap_signaling()
avdtp_signal(cmd=AVDTP_START)
lmp(opcode=LMP_ENCRYPTION_KEY_SIZE_REQ)
acl(encrypted=False)
hfp_at(command="ATD")
ssp(stage=IO_CAP_RESPONSE)
```

Predicates are composable (`&`, `|`, `~`).

### 8.4 Threat-model enforcement

Every active primitive checks the live cryptographic state of the targeted frame at the moment of invocation. The link tracks pairing and encryption transitions, so each frame has a known protection level (none, encrypted, encrypted+authenticated, encrypted+authenticated+integrity-protected).

- `drop`, `delay`, `reorder`, `reroute`, `replay` are always allowed (they require no plaintext knowledge — the attacker re-emits or repositions ciphertext based on framing alone). The framework logs the protection level of each invocation so experiments can interpret whether the receiver is likely to accept the resulting frame (e.g., AES-CCM replay typically rejected on MIC/nonce; unauthenticated frames typically accepted).
- `forge` and `rewrite` against a protected frame raise `ThreatModelViolation` with a clear message naming the frame and the protection level that blocks it (these primitives require constructing or modifying plaintext, which the attacker cannot do without keys).
- `unsafe=True` opt-out is available for "what-if crypto were broken" experiments. It logs a prominent marker in the event log.

This makes feasibility provable: a clean run = realizable attack under the network-only threat model.

### 8.5 Attack processes

An attack process is an `async` coroutine composing primitives, registered with the `AttackerLink` before the scenario runs. v1 ships:

- The framework with all primitives wired up.
- A no-op baseline (no rules registered) — used for scenarios that test the testbed itself.
- *No* concrete attack implementations. Specific attacks (KNOB, BLUR, BIAS, link-key reuse, multipoint hijack, etc.) are follow-up work that uses the primitives.

Example shape (illustrative, not v1 deliverable):

```python
async def knob_downgrade(link):
    link.rewrite(
        lmp(opcode=LMP_ENCRYPTION_KEY_SIZE_REQ),
        mutator=lambda p: p.replace(min_size=1),
    )
    link.rewrite(
        lmp(opcode=LMP_ENCRYPTION_KEY_SIZE_RES),
        mutator=lambda p: p.replace(size=1),
    )
```

## 9. Scenario / experiment harness

`pytest` + `asyncio`. A scenario builds nodes, attaches an `AttackerLink`, runs a timeline of operations, and asserts on resulting state and event log.

```python
async def test_multipoint_baseline(testbed):
    p, l1, ph1, ph2 = testbed.peripheral, testbed.laptop1, testbed.phone, testbed.phone2
    await testbed.pair_all()                  # SSP Numeric Comparison, fresh
    await testbed.connect(l1, ph1)            # both active; ph2 paired-only
    await testbed.a2dp_start(l1)
    await testbed.a2dp_start(ph1)             # policy: should preempt l1
    assert p.policy.active_a2dp_source is ph1
    assert testbed.events.no_threat_violations()
```

A scenario with no attack process registered is the canonical baseline. A standard scenario has phases: setup → pair → connect → multipoint timeline → assert.

A 4-device fixture for the default scenario lives in `bth.scenarios`.

## 10. Observability

- **btsnoop pcap export** per node and per Link — opens directly in Wireshark.
- **Structured event log** (JSON-Lines) — every pairing event, encryption transition, policy decision, attacker-primitive invocation, threat-model check, with timestamps and ordering.
- **Decoded protocol trace** via bumble's existing decoders (HCI, LMP, L2CAP, SDP, RFCOMM, AVDTP, AVRCP, HFP, SSP).
- **State snapshots** — at any point dump full testbed state: paired devices, link keys, encryption status, active connections, policy state, attacker rules.
- **Deterministic clock** by default in virtual mode — attacker timing primitives reproduce exactly across runs. Real clock for hardware-bridge modes.

## 11. Project structure

```
bth/
  pyproject.toml
  src/bth/
    nodes/          # Node, MultipointPolicy ABC, CommonConsumerPolicy
    link/           # AttackerLink, predicates, primitives, threat-model checks
    profiles/       # signaling-only A2DP / AVRCP / HFP wrappers over bumble
    pairing/        # SSP modes + legacy extension
    bridge/         # Mode 1 / Mode 2 hardware transport adapters
    scenarios/      # default 4-device fixture + helpers
    observability/  # btsnoop, event log, snapshots, deterministic clock
  tests/
    scenarios/      # pytest-driven experiments and baselines
  docs/superpowers/specs/
```

## 12. Out of scope for v1

- Real audio codecs (SBC / AAC / aptX / LC3 / CVSD) — payloads are opaque tagged tokens.
- BLE / LE Audio — Classic only.
- Over-air RF interception on bridged hops — would require Ellisys / Frontline / InternalBlue / SDR. Optional later extension as an additive observation stream.
- Pre-built attack implementations (KNOB, BLUR, BIAS, link-key reuse, multipoint hijack). v1 ships the primitives, threat-model gates, and a no-op baseline only.
- Vendor-specific multipoint policies as code. Mode 1 lets you observe and codify them yourself.
- iOS as a real central or peripheral — closed stack, not bridgeable.
- Bluetooth Classic scatternet topologies (single-piconet only in v1).

## 13. Acceptance criteria for v1

The framework is considered complete when:

1. The default 4-device scenario can be instantiated, paired (in any configured SSP or legacy mode), connected, and run through a multipoint timeline (A2DP source switch, HFP-call preemption, reconnect after power-cycle) using `CommonConsumerPolicy`, with a clean event log.
2. The `AttackerLink` exposes all primitives in §8 with threat-model enforcement, and a scenario with **no** attack process produces a clean baseline with zero threat-model violations.
3. Mode 1 can be configured to bridge a real peripheral via N USB dongles and produces per-central btsnoop and decoded event logs.
4. Mode 2 can be configured to bridge a real central to a virtual peripheral and produces a btsnoop and decoded event log.
5. Custom `MultipointPolicy` subclasses can be registered and exercised in scenarios.
6. Tests, observability artifacts, and a smoke scenario for each mode are in place.
