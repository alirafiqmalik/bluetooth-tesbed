# Research notes: Bluetooth multipoint headphones disconnect/reconnect bug

## Scope

An Android device and a laptop both connect to the same Bluetooth headphones. MPS 1.0 Section 3.1 names this a Multiple Profiles Multiple Devices (MPMD) arrangement. Pausing video on the Android device causes repeated Bluetooth disconnect and reconnect cycles on the headphones. A normal AVDTP Suspend does not happen.

This file collects two lines of research on that bug:

1. A formal SAPIC+/Tamarin trace analysis of the protocol logic. It tests whether the bug is a reachable consequence of an unconstrained specification (a "spec gap"), and not a one-off implementation fault.
2. A threat-model review of what a fourth, uninvolved Bluetooth device near the three real devices can observe or do in this setup.

A third file, `research-notes-cves.md`, is in progress in parallel. It covers CVEs specific to multipoint Bluetooth. This file references it but does not fold it in.

---

## Part 1: Formal trace analysis (SAPIC+ / Tamarin)

### Files

- `model/classic-audio-multipoint.spthy` -- the protocol-only model, with no lemmas. It has two roles: `Source(Self, HP)`, run as Tablet and Laptop, and `HeadphonesLink(HP, Self, Other)`, one per source link. It covers HCI connect, AVCTP/AVDTP channel setup, AVDTP Open/Start, AVRCP Pause, and AVDTP Suspend. After Suspend, the model gives an explicit nondeterministic choice between these outcomes: stay Open (compliant), AVDTP Close, AVDTP Abort, AVCTP disconnect, headphones-initiated ACL disconnect, or reactivation of the other source's suspended stream. No read specification (GAVDP, AVDTP, or MPS) defines what must happen here.
- `model/classic-audio-multipoint.lemmas.spthy` -- a copy of the model above, with 7 lemmas added, for verification only. The base file stays lemma-free.

### Fix made to the base model

`classic-audio-multipoint.spthy`, as first written, declared its process macros in call order: `Source` before `SourceStreaming`, and `SourceStreaming` before `SourceOpenIdle` (the Headphones macros followed the same pattern). Real `tamarin-prover` (v1.12.0) requires a macro declaration before its first reference. So the file did not parse. The fix reorders the macro declarations to callee-before-caller. No process logic changed. The file now parses, translates, and closes with no errors in tamarin-prover 1.12.0 ("Theory loaded" / "Theory translated" / "Theory closed").

### Known tooling caveat

`tamarin-prover` reports one non-fatal wellformedness warning: "There is an unlock that cannot be matched with a lock," on the lock/unlock pair inside `HeadphonesReactivateOther`. SAPIC+ has a known limit here: it cannot always pair a lock and unlock statement when the lock sits inside one branch of a wide `+` (external choice) chain. `HeadphonesStreaming` has 6 such branches. This warning does not reflect a change in protocol behavior. The team left it as-is. A restructure to silence the warning is itself a protocol change, and this modeling step must not make that change. Tamarin's own message warns that results depending on this lock are not reliable. The header of `classic-audio-multipoint.spthy` documents this caveat for later reference.

### Property-traceability table

| Source requirement | Class | Trigger event | Witness/forbidden fact | Ordering | Backends |
|---|---|---|---|---|---|
| Guard against vacuous "bad" lemmas | sanity/reachability | `AppPause` | `SuspendAccepted`, `AvdtpState(...,'streaming')` again, no `AclDown`/`AvctpDisconnected` in between | pause < suspend < re-stream | msr/proverif(blocked) |
| A6 reactivation branch not vacuous | sanity/reachability | `SuspendAccepted` | `ActiveSourceAssigned` for a different source | suspend < assign | msr/proverif(blocked) |
| "Teardown without Close" pattern | reachability/ordering | `SuspendAccepted` | `AclDown`, no `AvdtpState(...,'idle')` between | suspend < acldown | msr/proverif(blocked) |
| Reported "repeated" disconnects | reachability/ordering | `AclDown` (1st) | `ConnectAttempt` + `AclDown` (2nd), distinct session IDs | acldown1 < reconnect < acldown2 | msr/proverif(blocked) |
| Concurrency: both sources "active" | state-consistency | `AvdtpState(...,'streaming')` x2 | no `SuspendAccepted` orders either first | Src1 != Src2 | msr/proverif(blocked) |
| Concurrency: session mixup (naive) | state-consistency | `ActiveSourceAssigned` | `AvdtpState` for a different session ID | assign < state | msr/proverif(blocked) |
| Concurrency: session mixup (no legitimate session) | state-consistency | `ActiveSourceAssigned` | `AvdtpState` for a session ID that never had `ConnectAttempt` | assign < state | msr/proverif(blocked) |

### Environment and tooling

- **Tamarin**: not preinstalled. The team downloaded the prebuilt `tamarin-prover-1.12.0-linux64-ubuntu.tar.gz` release from the official GitHub repository, and ran it directly with no build step. `tamarin-prover --version` confirms this: version 1.12.0, Maude 3.3.1.
- **tamarin-troop.py**: also not preinstalled. The plugin's `verify-multiprover.py` wrapper needs this script internally. The team fetched it from the tamarin-prover GitHub repository as a standalone script.
- **ProVerif**: preinstalled, v2.05, but blocked for this model. See below for the cause.
- **DeepSec**: not installed, and not necessary. Reachability lemmas fall outside DeepSec's applicable property class.

### Lemma status matrix (native `tamarin-prover 1.12.0`, `--prove`)

| Lemma | Tamarin status | Steps |
|---|---|---|
| `sanity_compliant_pause_suspend_stay_open_then_resume` | **verified** | 14 |
| `sanity_cross_source_reactivation_reachable` | **verified** | 7 |
| `symptom_acl_teardown_without_avdtp_close` | **verified** | 7 |
| `symptom_repeated_disconnect_reconnect_cycles` | **verified** | 9 |
| `consistency_both_sources_streaming_unordered` | **verified** | 8 |
| `consistency_session_mixup_naive` | **verified** | 7 |
| `consistency_session_mixup_no_legitimate_session` | **verified** | 8 |

One batch run proved all 7 lemmas, in 166.5 seconds total. "Verified" means Tamarin found a concrete witness trace for the `exists-trace` lemma.

**ProVerif backend.** The `tamarin-prover -m=proverif` translation succeeds, but the generated `.pv` file fails to parse in the installed ProVerif 2.05, for two reasons. First, hyphenated tag literals such as `'avctp-connected'` are not valid ProVerif identifiers. The team applied a mechanical, meaning-preserving fix (hyphen to underscore) to the generated file only, and never touched the `.spthy` source. Second, after that fix, ProVerif still rejects the `new StateChannel:channel[assumeCell]` syntax that encodes the SAPIC+ global store and locks. That annotation controls how ProVerif treats state channels, so the team did not hand-patch it. This is a genuine backend and version incompatibility for this model in this environment, separate from the Tamarin results. The team does not count it as a failed proof.

The team also ran the official `verify-multiprover.py`/`tamarin-troop.py` wrapper end to end. It reported `unknown` for all 7 lemmas on both backends. For Tamarin, the cause is `tamarin-troop`'s hardcoded 5-second per-heuristic job timeout (`JOB_TIMEOUT = 5` in its source), which is shorter than the real proof time for several lemmas. This is not a real analysis result. For ProVerif, the wrapper hit the same translation failure described above, independently. The wrapper adds nothing beyond the native Tamarin runs, so the native runs are the authoritative result.

### Synthesis

**1. Is the reported loop a specification gap?** Yes, and cleanly so within the model. Two lemmas confirm this: `symptom_acl_teardown_without_avdtp_close` and `symptom_repeated_disconnect_reconnect_cycles`. Both are verified reachable using only the honest `+`-branches already present in `HeadphonesStreaming` and `SourceOpenIdle`. No rule was broken, and nothing was added, to reach them. Both witnesses use the plain `hci-disc-ind`/`0x13` or `hci-disc-req`/`0x16` branches directly after `SuspendAccepted`, with no `AvdtpState(...,'idle')` between them. In other words, the ACL tears down without an AVDTP Close or Abort first. This recurs across independently replicated sessions of the same source identity. These outcomes sit as siblings of "stay Open" in a genuinely unconstrained choice, because no read specification governs this point. This traces the outcomes directly back to the documented standardization gap.

**2. Is there a distinct concurrency or consistency bug beyond the modeled policy ambiguity?** Yes, and this finding is stronger than expected. `consistency_both_sources_streaming_unordered` verifies through the simplest possible witness: Tablet and Laptop each run their plain initial connect, open, and Start sequence independently, and `HeadphonesOpen` accepts either one without condition. It never checks `'active-source'` or the peer's `avdtp-stream` state before it writes `'streaming'` and fires `ActiveSourceAssigned`. This is not a subtle interleaving race around the reactivation handoff. The Start-acceptance path has **no arbitration logic at all**. The `lock`/`unlock` around `<'active-source',HP>` protects only the write itself from a tear. It does not, and by its placement cannot, enforce a "one active source" invariant.

The two session-mixup lemmas also verify, with one caveat. The "no legitimate session" variant rules out the benign case (one principal running multiple legitimate concurrent sessions with distinct fresh session IDs, which the model's replication expects) by requiring the mismatched session ID to have never had a `ConnectAttempt`. This lemma still verifies. Its witness trace shows why: the Dolev-Yao attacker drives the Headphones-side role directly, with a spoofed `'Laptop'`-tagged message for a session that no real `Source()` process ever started. This traces back to the model's lack of authentication (session IDs and identities travel in the clear, unbound to any real device), and not to a same-thread variable-binding bug. SAPIC+ bindings are single-assignment, so that kind of corruption cannot happen structurally. This lemma does not isolate "concurrency bug" from "expected unauthenticated-network artifact." The team reports this limit rather than treats it as a second confirmed bug.

One more finding stands out. The witness for `sanity_compliant_pause_suspend_stay_open_then_resume` runs through `HeadphonesReactivateOther`: the *other* source's suspend reactivates this one. The "stay Open" branch is a literal dead end (`0`), with no honest continuation that re-arms Start for the same source. So in this model, the "good" outcome and the cross-source-takeover mechanism are not independent. The only path back to normal streaming after a compliant suspend runs through the very machinery under scrutiny.

**Scope of the claim.** All of the above is a property of this SAPIC+ model. The model's own header documents it as an honest encoding of real spec ambiguity (assumptions A5 and A6), plus explicit over-approximations (A8, no authentication per A1). This is not a claim about what any specific headphone firmware does. The model shows that the disconnect/reconnect-loop symptom, and a want-of-arbitration concurrency issue, are both reachable without a violation of any documented spec constraint. It does not show that real firmware takes these paths. It shows only that nothing in GAVDP, AVDTP, or MPS forbids these paths.

---

## Part 2: External-device threat model

Full detail: `multipoint-external-device-threat-model.md`. Scope: a device that is not the Android source, the laptop source, or the headphones, but sits in RF range of all three. Citations below point to the local extracted spec text (`spec-text/`), unless the note marks external literature. A note marked **Inference** goes beyond what a cited source states.

### 1. Passive observation (no pairing, no authorization)

- **Discoverability vs. connectability.** Core Vol 3, Part C (GAP) Section 4.1: a non-discoverable device "shall never enter the INQUIRY_SCAN state." Section 4.2: a connectable device "responds to paging." A bonded headset almost always stays connectable, so its bonded sources can reconnect.
- **FHS packet leak (the largest single finding).** Core Vol 2, Part B Section 6.5.1.4: the FHS packet carries the sender's BD_ADDR, Class of Device, and real-time clock. The spec states plainly: "is not encrypted. No payload header or MIC is present." Section 8.3.3.2 confirms that this packet goes out on every page response, that is, on every reconnect. That includes every cycle of the reported loop. An outside listener can sync to the headphones' page-scan channel. From there it can capture the full BD_ADDR and Class of Device of whichever source reconnects, in clear text, timed to each glitch, with no need to touch any encrypted payload. The two sources have different addresses, so this alone tells an outside listener which source cycles.
- **The hopping sequence is not secret.** The piconet hop sequence derives from the Central's address and clock (Core Vol 1 Part A / Vol 2 Part B). One captured FHS packet gives an outsider everything needed to follow the AFH hopping sequence -- the method that real sniffer hardware (Ubertooth-class) uses.
- **Encryption hides higher-layer headers.** Core Vol 2, Part B Section 7: with AES-CCM, only the payload body and MIC are encrypted, and not the baseband payload header or CRC. L2CAP, AVCTP, and AVDTP framing sit inside the encrypted body. Once the ACL link is encrypted (mandatory for AVDTP/AVCTP under GAP Security Mode 4), an outsider cannot see AVCTP/AVDTP framing or opcodes. What remains visible is baseband-level metadata: timing, packet-type or slot occupancy, RSSI, and connection setup/teardown events.
- **Traffic-timing side channel.** External source: Ludant et al., "Every Byte Matters: Traffic Analysis of Bluetooth Wearable Devices," IMWUT/UbiComp 2021 (arXiv:2105.11172). Packet timing and size metadata alone let a passive eavesdropper fingerprint devices and infer app-level events. **Inference:** this method can reveal play, pause, and reconnect transitions per source here, but no cited paper shows the specific case of two sources that share one sink.
- **Class of Device**, carried in the FHS payload, identifies device category before an outsider learns any device name.
- **LE Audio path.** Advertising can occur regardless of discoverable status (GAP Section 9.2.2.2). Service existence (PACS `0x1850`, ASCS `0x184E`, MCS `0x1848`/GMCS `0x1849`) is visible pre-bonding. Characteristic values are gated (see Part 2, Section 5). LE resolvable private addresses (Core Section 5.4.5) block naive MAC tracking by an unbonded outsider, but Section 5.4.6 itself notes that unencrypted advertising payload content can still fingerprint a device despite address rotation. External corroboration: Becker, Li, and Starobinski (PETS 2019) found persistent identifying tokens that survive RPA rotation on real hardware. Celosia and Cunche (WiSec 2019) re-identified devices through GATT table structure. Givehchian et al. (IEEE S&P 2022) defeated RPA rotation through PHY-layer (CFO) hardware fingerprinting.
- **RSSI and proximity.** The spec does not define this as an inference feature, but any receiver can measure it. **Inference:** combined with the FHS leak's exact timing and identity, RSSI can show which physical source sits near the headphones at reconnect time.

### 2. Active but non-intrusive probing (no bonded or authenticated relationship)

- Core Vol 2 Part C Section 2.1: a Remote Name Request retrieves a device's friendly name "without requiring an explicit ACL connection."
- Core Vol 3 Part B (SDP) Section 6: "In Security Mode 4, SDP should use no security." GAP Section 5.2.2.8 restricts Security Mode 4 Level 0 (no authentication, no encryption) to a short list that names SDP explicitly. **Conclusion:** an outside device that opens an ACL to a connectable headset can run full SDP service discovery. This enumerates A2DP/AVRCP/HFP service records, PSMs, feature bitmaps, and profile versions, with zero pairing or authentication. This is a deliberate spec trade-off, and not a bug, but it exposes the headphones' exact profile and version configuration, including the fact that it accepts multiple concurrent peers.
- A2DP Section 6.2 defers to GAP, and GAP Section 5.2.2 requires "at least an unauthenticated link key and enabling encryption for all connections except those allowed to have security level 0." SDP is the only Level-0-eligible service here. An outside device therefore cannot open an AVDTP/AVCTP session, or read stream state, without it first completing at least unauthenticated SSP pairing (see Part 2, Section 3).
- ATT (Core Vol 3 Part F) Section 3.4.1.1 defines "Insufficient Authentication" and "Insufficient Encryption" errors, returned on reads or writes of protected attributes. **Inference:** service and characteristic discovery is typically not itself gated, so an outsider can enumerate that a GATT server exposes PACS, ASCS, and MCS, while any read of the actual state returns an authentication or encryption error.
- If the headset ever becomes discoverable (for example, to add a source): GAP Sections 4.1 and 8.4 -- the Extended Inquiry Response exposes Class of Device, name, and supported-service UUIDs to any inquiring device in range.

### 3. Interception and MITM conditions

- Core Vol 1 Part A Section 5.2.3: SSP's numeric-comparison and passkey methods target a "1 in 1,000,000" probability of MITM success. Section 5.2.4 defines four association models. Numeric Comparison and Passkey Entry give MITM protection, contingent on correct user verification. **Just Works** "provides ... no protection against the MITM attack" -- the spec's own canonical example is a "cell phone/mono headset," which means **Bluetooth headphones sit, by spec design, in the pairing-method category with zero MITM protection**. Out of Band pairing resists MITM only if the OOB channel itself does.
- Legacy 4-digit-PIN pairing is trivial to brute-force from a recorded exchange. SSP raises this to roughly 96-128 bits against passive eavesdropping (Section 5.2.2). LE legacy Just Works and Passkey Entry give no passive-eavesdropping protection at all (Section 5.4.1). Only LE Secure Connections matches BR/EDR SSP.
- **What an attacker needs, per spec: presence during pairing, and not an existing bond.** Against an already-bonded pair, the Core spec gives no mechanism for a zero-relationship device to derive or guess the link key or LTK.
- **Documented real-world attacks that erode this boundary:**

  | Attack | Source | Needs presence at original pairing? | Needs attacker's own prior bond? | Mechanism |
  |---|---|---|---|---|
  | KNOB | CVE-2019-9506 -- Antonioli et al., USENIX Sec 2019 | No -- exploits entropy renegotiation on every encryption restart, even on an already-bonded link | No | Forces 1-byte key entropy through an on-path LMP rewrite, then brute-forces the key in real time |
  | BIAS | CVE-2020-10135 -- Antonioli et al., IEEE S&P 2020 | No | No | Spoofs a BD_ADDR the target already trusts. Abuses legacy unilateral authentication and role switching |
  | BLURtooth | CVE-2020-15802 -- arXiv:2009.11776 | No | Device must accept a new pairing attempt on one transport | Abuses Cross-Transport Key Derivation to downgrade or overwrite the key on the other transport |
  | BLESA | Wu et al., USENIX WOOT 2020 | No | No | Exploits optional or unenforced mutual authentication during LE reconnection |
  | BrakTooth | ASSET Group | No (attacker's own connection) | No | Malformed LMP packets crash or deadlock the stack -- a denial of service, not a takeover |
  | "Stealtooth" | arXiv:2507.00847 (2025, unreviewed) | No | No | Claimed link-key overwrite through a spoofed low-security pairing request -- unconfirmed and emerging |

- **Net assessment.** Per spec alone, zero-relationship interception of an already-bonded link is not possible. In practice, KNOB and BIAS remove the "must be present at initial pairing" requirement, because they attack the encryption-restart and authentication steps that recur on every reconnect. **Inference:** the reported pause-disconnect-reconnect loop retriggers exactly those steps on each cycle. This gives an attacker repeated fresh opportunities, and not one rare initial-pairing window -- a target-of-opportunity multiplier that the cited papers do not themselves discuss for this scenario.

### 4. Command injection potential specific to this scenario

- **(a) Injecting into an existing, authenticated and encrypted session.** AVCTP/AVDTP require encryption. Once encrypted, the entire L2CAP/AVCTP/AVDTP payload is protected, and each ACL logical transport is scoped to its two bonded devices through LT_ADDR and the link key. The Core spec gives no mechanism for a non-participant to inject valid packets into someone else's established encrypted ACL. That injection needs ciphertext that is valid under a key the outside device does not hold. Spoofing AVDTP Suspend, Close, or Abort, or AVRCP Pass-Through, therefore reduces to first breaking encryption or authentication (the KNOB/BIAS-class attacks above), and is not a distinct AVRCP/AVDTP-specific weakness. No documented paper shows direct injection into an already-bonded, already-connected session by a zero-relationship party, as distinct from an attack on a device that the attacker first pairs with directly (for example, the 2004-era "Car Whisperer").
- **(b) Becoming an unauthorized third source, to exploit the MPMD arbitration gap.** MPS Section 3.1 states that MPMD devices "are not aware of being part of a multi device scenario," and adds no access-control requirement beyond normal GAP/SSP pairing for a device to become a source. **The arbitration gap that plausibly causes the reported bug is not itself an authentication bypass. It cannot get an outsider in.** But once a device is legitimately bonded (through an invited pairing, or through BIAS/KNOB impersonation of an already-trusted address), that device becomes subject to, and can trigger or worsen, the same undefined arbitration behavior already identified as the likely root cause. Nothing in MPS, A2DP, or AVRCP distinguishes a long-standing source from a newly added one. **Inference:** a third, attacker-added source, when it pauses or plays, looks identical to the existing two-source ambiguity, from the headphones' firmware's point of view.
- **Conclusion.** The spec gap that causes the reported bug does not weaken authentication or encryption, and does not allow message injection from outside an existing bonded relationship. It becomes attacker-relevant only after an outsider already holds status as an authorized peer.

### 5. What the external device cannot get, and why

- It cannot decrypt audio, AVRCP/AVDTP command content, or LE Audio ASE/MCS state, on an already-bonded encrypted link. SSP and LE-SC keys carry roughly 96-128 bits of ECDH-derived entropy, which resists passive brute-force.
- It cannot resolve LE resolvable private addresses without the bonding-time IRK (Section 5.4.5). This defeats naive MAC tracking, but not the payload-fingerprinting techniques cited above.
- It cannot read PACS, ASCS, or MCS characteristic values pre-bonding. The PACS/ASCS characteristic tables mark these "Encryption required," and ATT enforces this with Insufficient Authentication and Insufficient Encryption errors.
- It cannot covertly complete SSP or LE-SC pairing against an unwilling device, because Numeric Comparison and Passkey Entry both require user interaction. Just Works is the exception, and only when the attacker sits present during that specific pairing ceremony.
- It cannot brute-force pairing without limit. Core Vol 3 Part H Section 2.3.6 mandates an exponentially increasing delay after each failed attempt.
- It cannot inject into an ACL logical transport that it is not party to, without it first breaking encryption or authentication.
- It cannot get anything from a device that is genuinely non-discoverable and non-connectable -- but that is not the realistic steady state here, because the headset must stay connectable for its bonded sources to reconnect. This is exactly why the FHS/paging leak applies to this scenario.
- It cannot use the MPMD/MPS arbitration ambiguity to bypass authentication. This gap is a policy gap among already-authorized peers, and not a security-boundary flaw.

---

## Part 3: Cross-cutting synthesis

The formal analysis (Part 1) and the threat model (Part 2) connect into one attack chain.

1. **Getting in as an unauthorized peer stays the hard part, and the arbitration gap gives no help with it.** An outsider needs either an invited Just Works pairing (headphones sit, by spec design, in the device class with zero MITM protection), or a KNOB/BIAS-class attack that impersonates an already-trusted device address with no need for presence at the original pairing. The reported bug's own repeated reconnect cycles matter here: each cycle retriggers encryption and re-authentication, exactly the steps that KNOB and BIAS attack. So the bug itself creates repeated windows of opportunity, in place of one rare pairing event.
2. **Once bonded as a third source, the newly confirmed formal finding applies directly.** `consistency_both_sources_streaming_unordered` (Part 1) shows that the headphones' Start-acceptance path has no arbitration check at all. It never consults who is currently active before it marks a new source streaming. A rogue third source therefore needs no race against a reactivation window, and no exploit of subtle timing: it can send AVDTP Start at any time and gain acceptance, and directly contest or seize the active-stream slot. This raises Part 2's Section 4(b) inference, that a rogue source can worsen the same ambiguity, from a reasonable guess to a formally confirmed mechanism.
3. **The chain stays bounded.** The rogue device cannot inject into the Tablet's or Laptop's existing encrypted sessions (Part 2, Section 4(a)). It needs its own separate bonded session, to reach the no-arbitration-check path at all. So this finding sharpens the picture of "how bad matters get once inside," and not "how to get in for free."

**Caveat that carries through both parts.** This is a property of the formal model (Part 1), and of cited spec and attack literature (Part 2), and not a demonstrated result against specific real headphone firmware. It stands as a well-grounded hypothesis worth a test against real hardware, and not as a confirmed exploit.

---

## Source files

- `model/classic-audio-multipoint.spthy` -- protocol-only SAPIC+ model, with fixed macro ordering and a documented tooling caveat.
- `model/classic-audio-multipoint.lemmas.spthy` -- lemma copy, used for verification.
- `multipoint-external-device-threat-model.md` -- full external-device threat model (Part 2 source).
- `research-notes-cves.md` -- multipoint-specific CVE review (a parallel effort, not folded into this file).
- `scenario-protocol-map.md`, `classic-audio-notes.md`, `le-audio-notes.md`, `capture-analysis-checklist.md` -- original scenario and spec-mapping notes.
- `spec-text/` -- extracted Bluetooth specification text (CORE, A2DP, AVCTP, AVDTP, AVRCP, MPS, PACS, ASCS, and others), cited throughout this file.
