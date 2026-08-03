# Phase 0 corpus — Classic Bluetooth Multipoint

Seeded from `research-notes/research-notes-cves.md` (per ADR: see `research_bot/docs/adr/`), not built
from scratch. Three "direct hit" multipoint-relevant CVE families, each a `.json` record in
the §4.3 schema:

- `attack-001-airoha-race-chain.json` — CVE-2025-20700/20701/20702, connection-displacement via
  a vendor debug protocol. Most relevant found precedent for this workspace's scenario, but a
  different mechanism (debug-protocol auth bypass, not an arbitration-policy gap).
- `attack-002-ctkd-key-overwrite.json` — CVE-2022-20361, cross-transport key overwrite.
- `attack-003-badbluetooth-profile-trust.json` — CVE-2020-35473 (ID unconfirmed, see the
  record's `limitations`), Android per-profile trust gap.

**Negative finding, also part of the corpus**: no Bluetooth SIG advisory or CVE exists for MPS
1.0/multipoint arbitration itself — it's a usage/interoperability profile, not a security-critical
component with its own CVE history (per `research-notes/research-notes-cves.md`). This means our
`model/classic-audio-multipoint.spthy` work is in under-studied territory, not a rediscovery of
a named issue — worth stating explicitly rather than implying prior art exists where it doesn't.

None of these three are yet `validation_status: reproduced-model` — all are `literature-only`.
Producing a SAPIC+ fragment for any of them (especially attack-001, the closest precedent) would
be a natural next corpus-maturation step, but is not required for the current model, which
already covers the arbitration-gap scenario directly rather than any of these three named CVEs.
