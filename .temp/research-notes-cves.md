# Multipoint-specific Bluetooth CVEs

## Scope and method

This note lists CVEs and advisories about multipoint Bluetooth behavior. Multipoint behavior includes these mechanisms:

- Multiple Profiles Multiple Devices (MPMD) and Multiple Profiles Single Device (MPSD) arrangements, per MPS 1.0
- Multi-device or multi-connection management
- Cross-transport key derivation (CTKD). CTKD lets one device hold concurrent BR/EDR and LE links, so it is a multi-link mechanism by nature
- Concurrent-connection handling
- Source-switching or handoff between multiple bonded peers of one device

This note does not repeat CVEs already logged in `multipoint-external-device-threat-model.md`. That file lists KNOB (CVE-2019-9506), BIAS (CVE-2020-10135), BLURtooth (CVE-2020-15802), BLESA, and BrakTooth. Those are general pairing and encryption weaknesses. They apply to any Bluetooth device, not only multipoint devices. This note adds only items that name multipoint, multi-connection, or multi-profile behavior as the cause.

The search covered these sources in August 2026: NVD, CVE.org-linked write-ups, vendor and researcher advisories, and academic paper indexes. Each finding below carries one of three tiers:

- **Direct hit** -- the source itself names multipoint, multi-connection, or multi-profile behavior as the mechanism.
- **Adjacent/related** -- a general BR/EDR or LE bug. In a multipoint setup it can behave differently, but the source does not discuss multipoint behavior.
- **Speculative** -- a connection this note's author infers. The source does not state it.

A companion file, `research-notes.md`, covers the rest of this investigation's findings. Another agent writes that file at the same time. This note does not depend on it.

## Findings

| ID | What it is | Multipoint mechanism | Severity | Affected stack/vendor | Tier |
|---|---|---|---|---|---|
| CVE-2025-20700 | Missing authentication for the Airoha RACE debug protocol, reachable over a BLE GATT service on true-wireless earbuds and headphones | The advisory states this directly, for multi-connection-capable devices: "the original audio connection is still likely to drop when the microphone is enabled on the attacker connection." An attacker device connects as an unauthenticated extra peer alongside the legitimate phone. | CVSS 3.1: 8.8 (High). Vector: AV:A/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H. CWE-306, Missing Authentication for Critical Function. | Airoha Bluetooth SoCs (AB156x/157x/158x/159x, AB1627 families), used in 28+ confirmed earbud and headphone models from Sony, Bose, Jabra, JBL, Marshall, Beyerdynamic, Teufel, JLab, and others. | Direct hit |
| CVE-2025-20701 | Incorrect authorization in the same SDK. A device can pair with the headphones without user consent. | This is the entry step. It lets an attacker join as an unauthorized extra connection -- the precondition for the multi-connection displacement behavior under CVE-2025-20700. | CVSS 3.1: 8.8 (High), same vector as above. | Same Airoha chipset family. | Direct hit |
| CVE-2025-20702 | Unauthorized access to the RACE custom protocol. This gives arbitrary read and write access to the device's memory map. | Chained with the two CVEs above: an attacker reads the Bluetooth link key from flash memory, then spoofs the headphones' address and uses that key to impersonate the headphones to the victim's phone. This is a direct connection-takeover mechanism, specific to how the headphones manage which device they trust. | CVSS 3.1: 8.8 (High), same vector as above. | Same Airoha chipset family. | Direct hit |
| CVE-2022-20361 | A second, later-reported Cross-Transport Key Derivation (CTKD) issue. It follows the original BLURtooth research (CVE-2020-15802, already logged in the companion file). | CTKD exists so that one device can hold concurrent BR/EDR and LE bonds, by deriving one transport's key from the other. This makes it a multi-link key-management mechanism by definition. The bug lets an attacker overwrite or downgrade the key on the transport it did not pair over. | Not confirmed in the sources reviewed for this note. | Any dual-mode (BR/EDR + LE) stack that implements CTKD, tracked through Bluetooth SIG and CERT/CC VU#589825. | Direct hit |
| CVE-2020-35473 (ID as reported by multiple secondary sources -- see caveat below) | "BadBluetooth" (Xu, Diao, et al., NDSS 2019). Android's Bluetooth trust model checks a device once, at pairing time. It does not check again when that same paired device later adds or switches which Bluetooth profile it uses. A malicious peripheral can add a profile it was never authorized for. The device then inherits trust automatically, with no notice to the user. | This is directly about managing multiple Bluetooth *profiles* on one paired device -- the same "multiple profiles" concept MPS 1.0 formalizes. The exploit works because trust is not scoped per profile. | Secondary sources report this as a Google-rated "high severity" design flaw. No CVSS vector is confirmed directly against NVD in this research pass. | Android Bluetooth stack, tested by the researchers across Android 5.1-8.1. | Direct hit, but see ID caveat |

### Caveat on CVE-2020-35473

Several secondary write-ups state that Bluetooth SIG assigned CVE-2020-35473 to the BadBluetooth finding. The NVD record under CVE-2020-35473 describes a different issue instead: a Bluetooth LE advertisement and scan-response side channel that can defeat Resolvable Private Address privacy. This note does not confirm the CVE number against a primary Bluetooth SIG or NVD source.

The underlying finding is solid. Android's per-profile trust gap comes from a peer-reviewed NDSS 2019 paper, cited above. Only the CVE number itself remains unconfirmed.

## Negative finding

Bluetooth SIG's security-notice page carries no advisory named "multipoint" or "multiple simultaneous connections." This absence is expected. MPS 1.0 is a usage and interoperability profile. It sits on top of standard BR/EDR connection handling. MPS 1.0 is not a security-critical component itself, so it has no independent CVE history.

Each multipoint-relevant finding above is a bug in how one vendor implements multi-connection or multi-profile handling. Examples: Airoha's SDK, Android's profile-trust model, and CTKD's key handling. None of these findings is a flaw in the MPS specification text itself.

This absence is a useful research finding on its own. The specification-gap analysis in this workspace (`scenario-protocol-map.md`, `classic-audio-notes.md`) is not a named CVE-class issue in the wider Bluetooth-security research community. This gap appears to be under-studied territory, not a rediscovery of known work.

## Summary

- **Direct hit**: 5 (CVE-2025-20700, CVE-2025-20701, CVE-2025-20702, CVE-2022-20361, and CVE-2020-35473, with the ID caveat above).
- **Adjacent/related**: 0 logged here. The search found general BR/EDR bugs, such as unrelated BlueZ and AVRCP memory-safety CVEs. These lack a clear multi-connection angle, so this note leaves them out instead of padding the list.
- **Speculative**: 0.
- The most relevant finding for this workspace's scenario is the Airoha RACE chain (CVE-2025-20700, CVE-2025-20701, CVE-2025-20702). This is a 2025 disclosure about true-wireless headphones. The advisory text describes how a second, attacker-controlled Bluetooth connection can displace an existing legitimate audio connection. This is the same multi-connection surface as this workspace's headphones scenario. The mechanism differs, however: the RACE chain exploits a debug protocol, not the arbitration policy gap under investigation elsewhere in this workspace.
- No dedicated MPS or multipoint-specification CVE exists. Each finding here is an implementation-level bug in how a specific stack handles multiple connections or profiles, not a flaw in the MPS text itself.
