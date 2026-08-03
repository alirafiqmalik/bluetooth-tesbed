# Fourth-device threat model: Bluetooth multipoint headphones (Android + laptop -> same headset)

Scope: a device that is not the Android source, the laptop source, or the headphones, but is in RF range of all three. All citations are to the local extracted spec text (`spec-text/`) unless marked as external literature. Statements beyond what a cited source states are marked **Inference**, consistent with the convention used elsewhere in this directory.

---

## 1. Passive observation (no pairing, no authorization)

**Discoverability vs. connectability is the key boundary.** Per Core spec Vol 3, Part C (GAP) Section 4.1, a non-discoverable device "shall never enter the INQUIRY_SCAN state" -- a bonded headset not currently accepting new pairings will typically not answer inquiry. Section 4.2 defines connectability separately: a connectable device "responds to paging." A bonded headset almost always **remains connectable** (keeps page-scanning) so its bonded sources can reconnect -- this is the behavior exploited below.

**The FHS packet is the single biggest passive-observation finding.** Core Vol 2, Part B (Baseband) Section 6.5.1.4: the FHS packet carries the sender's Bluetooth Device Address, Class of Device, and real-time clock, and **"is not encrypted. No payload header or MIC is present."** Section 8.3.3.2 confirms the Central transmits an FHS packet containing its BD_ADDR, CoD, and clock on every page response -- i.e. on **every reconnect**, including each cycle of the reported pause -> disconnect -> reconnect loop. An outside listener synchronized to the headphones' page-scan channel can therefore capture, in clear text, the full BD_ADDR + Class of Device of whichever source is reconnecting, timed exactly to each audible glitch -- without touching any encrypted payload. Since the two sources have different addresses/CoDs, this alone lets an outside listener **tell which source is cycling**.

**Hopping-sequence derivation is not secret.** The piconet hop sequence is algorithmically derived from the Central's address and clock (Core Vol 1 Part A / Vol 2 Part B). Capturing one FHS packet gives an outside device everything needed to follow the full AFH hopping sequence for that link's duration -- the mechanism real BR/EDR sniffer hardware (Ubertooth-class) uses in practice.

**Once encryption is enabled, higher-layer headers are hidden.** Core Vol 2, Part B Section 7: with AES-CCM, "only the payload body and MIC shall be encrypted; the payload header and CRC shall not be encrypted" -- but L2CAP/AVCTP/AVDTP framing lives inside the encrypted payload *body*, not the baseband payload header. Once the ACL link is encrypted (mandatory for AVDTP/AVCTP under GAP Security Mode 4), an outside listener cannot see AVCTP/AVDTP session framing or opcodes in the clear. What remains observable is baseband/HCI-adjacent metadata only: timing, packet-type/slot occupancy, RSSI, and connection setup/teardown events (FHS, role switch).

**Traffic-pattern/timing side channel (no decryption needed).** External: Ludant et al., *"Every Byte Matters: Traffic Analysis of Bluetooth Wearable Devices,"* IMWUT/UbiComp 2021 (arXiv:2105.11172) -- packet timing/size metadata alone lets a passive eavesdropper fingerprint devices and infer app-level events. **Inference:** applied here, this could plausibly let an outsider infer "stream active / paused / reconnecting" transitions per source purely from traffic cadence, but no published result specifically demonstrates "detect two sources sharing one sink" -- this extension is mine, not a cited finding.

**Class of Device** (in the FHS payload) durably identifies device category (headset, computer, phone) even before any name is known.

**LE Audio path, if applicable.**
- Advertising is broadcast regardless of "discoverable" status: GAP Section 9.2.2.2 -- a non-discoverable device "may send advertising events," just without the General Discoverable flag set.
- Service *existence* (PACS `0x1850`, ASCS `0x184E`, MCS `0x1848`/GMCS `0x1849`) is discoverable pre-bonding; characteristic *values* are gated (see Section 5).
- LE address privacy (Core Section 5.4.5): resolvable private addresses rotate and are only resolvable by a peer holding the IRK from bonding -- an unbonded outsider can't resolve them by address alone. But Section 5.4.6 itself notes unencrypted advertising payload content can still fingerprint a device despite address rotation. External corroboration: Becker/Li/Starobinski (PETS 2019) found persistent identifying tokens surviving RPA rotation on real hardware; Celosia & Cunche (WiSec 2019) re-identified devices via GATT table structure; Givehchian et al. (IEEE S&P 2022) defeated RPA rotation entirely via PHY-layer (CFO) hardware fingerprinting.

**RSSI/proximity.** Not spec-defined as an inference feature, but any receiver can measure it. **Inference:** combined with the FHS leak's exact timing/identity, RSSI could plausibly indicate which physical source is near the headphones at reconnect time.

---

## 2. Active but non-intrusive probing (no bonded/authenticated relationship)

**Paging without pairing is explicitly possible.** A bonded headset stays connectable, so any device that knows its BD_ADDR (via the FHS leak in Section 1, or a Remote Name Request, or a discoverability window) can page it. Core Vol 2 Part C Section 2.1: a Remote Name Request "is used to find out the name of the remote device **without requiring an explicit ACL connection**" -- an outsider can retrieve the headphones' (often personally identifying) friendly name with zero pairing.

**SDP is explicitly permitted with zero security by design.** Core Vol 3 Part B (SDP) Section 6: "In Security Mode 4, SDP should use no security." GAP Section 5.2.2.8 restricts Security Mode 4 Level 0 (no auth, no encryption) to a short whitelist that explicitly includes SDP. **Conclusion: an outside device that can open an ACL to a connectable headset can run full SDP service discovery -- enumerating A2DP/AVRCP/HFP service records, PSMs, feature bitmaps, profile versions -- with zero pairing or authentication.** This is a deliberate spec trade-off (you must discover a device's services before deciding to pair), not a bug, but it does expose the exact profile/version configuration of the headphones, including that it's set up to accept multiple concurrent peers.

**AVCTP/AVDTP themselves require at least an unauthenticated encrypted link.** A2DP Section 6.2 defers to GAP, and GAP Section 5.2.2 requires "at least an unauthenticated link key and enabling encryption for all connections except those allowed to have security level 0." SDP is the only Level-0-eligible service here -- **an outside device cannot open an AVDTP/AVCTP session or read stream state without first completing at least unauthenticated SSP pairing** (Section 3 covers whether that's easy).

**LE GATT: structure vs. value.** ATT (Core Vol 3 Part F) Section 3.4.1.1 defines "Insufficient Authentication"/"Insufficient Encryption" errors returned on *read/write* of protected attributes. **Inference, consistent with the PACS/ASCS permission tables cited in Section 5:** service/characteristic *discovery* is typically not itself gated, so an outsider can enumerate that a GATT server exposes PACS/ASCS/MCS (i.e. "this is an LE Audio sink") while any read of actual state returns an authentication/encryption error.

**Inquiry response, if the headset is ever made discoverable** (e.g. user re-opens pairing mode to add a source): GAP Section 4.1/8.4 -- Extended Inquiry Response exposes CoD, name, and supported-service UUIDs to *any* inquiring device in range, not just the intended new source.

---

## 3. Interception / MITM conditions

**Spec-mandated MITM protection and its known limits.** Core Vol 1 Part A Section 5.2.3: SSP's numeric-comparison/passkey methods target "a 1 in 1,000,000 chance" of successful MITM. Section 5.2.4 defines four association models:
- **Numeric Comparison / Passkey Entry**: MITM-protected, but only if the user actually verifies/enters correctly.
- **Just Works**: "provides ... no protection against the MITM attack." The spec itself cites "cell phone/mono headset" as the *canonical* Just Works example -- **this exact device class (Bluetooth headphones) is, by spec design, in the pairing-method category with zero MITM protection.**
- **Out of Band**: MITM-resistant only if the OOB channel itself is.

Legacy 4-digit-PIN pairing is trivially brute-forced from a recorded exchange; SSP raises this to ~96-128 bits against *passive* eavesdropping (Section 5.2.2). LE legacy Just Works/Passkey Entry provide **no** passive-eavesdropping protection at all (Section 5.4.1); only LE Secure Connections matches BR/EDR SSP.

**What this requires from an attacker per spec: presence during pairing, not an already-bonded relationship.** All of the above weaknesses are exploitable only while the two legitimate devices are actively pairing. Against an already-bonded pair using SSP/LE-SC, the Core spec gives no mechanism for a device with zero prior relationship to derive or guess the link key/LTK.

**Documented real-world attacks that erode this boundary:**

| Attack | Source | Needs attacker present at original pairing? | Needs attacker's own prior bond? | Mechanism |
|---|---|---|---|---|
| KNOB | CVE-2019-9506; Antonioli et al., USENIX Sec 2019 | No -- exploits entropy renegotiation on *every* encryption restart, even on an already-bonded link | No | Forces 1-byte key entropy via on-path LMP rewrite, brute-forces in real time |
| BIAS | CVE-2020-10135; Antonioli et al., IEEE S&P 2020 | No | No | Spoofs a BD_ADDR the target already trusts; abuses legacy unilateral auth + role switching |
| BLURtooth | CVE-2020-15802; arXiv:2009.11776 | No | Device must accept a *new* pairing attempt on one transport | Abuses Cross-Transport Key Derivation to downgrade/overwrite the key on the other transport |
| BLESA | Wu et al., USENIX WOOT 2020 | No | No | Exploits optional/unenforced mutual auth during LE *reconnection* |
| BrakTooth | ASSET Group | No (attacker's own connection) | No | Malformed LMP packets crash/deadlock the stack -- DoS, not takeover |
| "Stealtooth" | arXiv:2507.00847 (2025, unreviewed) | No | No | Claimed link-key overwrite via spoofed low-security pairing request -- unconfirmed/emerging |

**Net assessment:** per spec alone, zero-prior-relationship interception of an already-bonded link isn't possible. In practice, KNOB and BIAS specifically remove the "must be present at initial pairing" requirement by attacking the *encryption-restart*/*authentication* steps that recur on every reconnect. **Inference:** the reported pause -> disconnect -> reconnect loop repeatedly re-triggers exactly those steps, giving an attacker repeated fresh opportunities rather than one rare initial-pairing window -- a target-of-opportunity multiplier the cited papers don't themselves discuss for this scenario.

---

## 4. Command injection potential specific to this scenario

**(a) Injecting into the existing, authenticated/encrypted session between headphones and a legitimate source.** AVCTP/AVDTP require encryption (Section 2); once encrypted, the entire L2CAP/AVCTP/AVDTP payload is protected (Section 1); each ACL logical transport is scoped to its two bonded devices via LT_ADDR and link key. **There is no mechanism in the Core spec for a non-participant to inject valid packets into someone else's established encrypted ACL** -- it would need ciphertext valid under a key it doesn't hold. Spoofing AVDTP Suspend/Close/Abort or AVRCP Pass-Through therefore reduces to first breaking encryption/authentication, i.e. falls back to the KNOB/BIAS-class attacks in Section 3, not a distinct AVRCP/AVDTP-specific weakness. No documented paper was found demonstrating direct injection into an already-bonded, already-connected session by a zero-relationship party (as distinct from attacking a device the attacker first pairs with directly, e.g. the 2004-era "Car Whisperer").

**(b) Becoming an unauthorized third source and exploiting the MPMD arbitration gap itself.** MPS Section 3.1 states MPMD devices "are not aware of being part of a multi device scenario," and imposes **no additional access-control requirement** beyond normal GAP/SSP pairing to become a source. So: **the arbitration gap that plausibly causes the reported bug is not itself an authentication bypass** -- it can't get an outsider *in*. But once a device *is* legitimately bonded (via an invited pairing, or via BIAS/KNOB impersonation of an already-trusted address), it is subject to -- and could trigger or worsen -- the exact same undefined arbitration behavior already identified as the likely root cause, since nothing in MPS/A2DP/AVRCP distinguishes a long-standing source from a newly added one. **Inference:** a third attacker-added source pausing/playing would look identical to the existing two-source ambiguity to the headphones' firmware, plausibly multiplying or worsening the same symptom -- this is a reasonable extension of the existing root-cause diagnosis, not something MPS states explicitly (it only discusses two-source scenarios).

**Conclusion:** the spec gap causing the reported bug does not weaken authentication or encryption and doesn't allow message injection from outside an existing bonded relationship. It only becomes attacker-relevant after an outsider is already an authorized peer (invited pairing, or a BIAS/KNOB-class bypass). External command injection into the two legitimate sessions is otherwise blocked exactly as the Core Security Specification intends, independent of the MPMD policy gap.

---

## 5. What the external device could NOT get, and why

- **Cannot decrypt audio, AVRCP/AVDTP command content, or LE Audio ASE/MCS state** on an already-bonded encrypted link: SSP/LE-SC keys carry ~96-128 bits of ECDH-derived entropy, not brute-forceable passively.
- **Cannot resolve LE resolvable private addresses** without the bonding-time IRK (Section 5.4.5) -- defeats naive MAC tracking, not the payload-fingerprinting techniques cited in Section 1.
- **Cannot read PACS/ASCS/MCS characteristic values** pre-bonding: explicitly marked "Encryption required" in the PACS/ASCS characteristic tables, enforced by ATT's Insufficient Authentication/Encryption errors.
- **Cannot covertly complete SSP/LE-SC pairing** against an unwilling device without the user interaction Numeric Comparison/Passkey Entry require -- Just Works is the exception, and only if the attacker is present during that specific pairing ceremony (Section 3).
- **Cannot brute-force pairing indefinitely**: Core Vol 3 Part H Section 2.3.6 mandates an exponentially increasing delay after each failed pairing attempt.
- **Cannot inject into an ACL logical transport it isn't party to** without first breaking encryption/authentication (Section 4a) -- addressing (LT_ADDR/access code) plus the link key scope traffic to the two bonded parties.
- **Cannot get anything from a genuinely non-discoverable, non-connectable device** -- but that isn't the realistic steady state here, since the headset must stay connectable for its bonded sources to reconnect (Section 1), which is exactly why the FHS/paging leak is realistic for this scenario.
- **Cannot use the MPMD/MPS arbitration ambiguity to bypass authentication** -- it's a policy gap among already-authorized peers, not a security-boundary flaw.

---

### Key files referenced

- `spec-text/CORE.txt` -- Core Spec v6.3: GAP Sections 4.1-4.2, 5.2-5.6 (security overview), Vol 2 Part B Section 6.5.1.4 (FHS packet), Section 8.3.3 (page response), Vol 3 Part H Section 2.3-2.3.6 (Security Manager), Vol 3 Part B Section 6 (SDP security), Vol 3 Part F Section 3.4.1.1 (ATT errors), Vol 3 Part C Section 5.2.2 (Security Mode 4)
- `spec-text/A2DP.txt` (Section 6.2), `AVCTP.txt`, `AVDTP.txt`, `PACS.txt`/`ASCS.txt` (characteristic security tables), `MPS.txt` (Section 3.1)
- `scenario-protocol-map.md`, `classic-audio-notes.md`, `le-audio-notes.md`, `capture-analysis-checklist.md` -- scenario grounding

External literature: KNOB (Antonioli et al., USENIX Sec 2019 / CVE-2019-9506); BIAS (Antonioli et al., IEEE S&P 2020 / CVE-2020-10135); BLURtooth (arXiv:2009.11776 / CVE-2020-15802); BLESA (Wu et al., USENIX WOOT 2020); BrakTooth (ASSET Group); Becker/Li/Starobinski (PETS 2019); Celosia & Cunche (WiSec 2019); Givehchian et al. (IEEE S&P 2022); Ludant et al. (UbiComp 2021, arXiv:2105.11172); Car Whisperer (trifinite.org).

Interpretation patterns above are diagnostic inferences layered on cited spec/literature statements, not Bluetooth requirements, consistent with the convention in `README.md`.
