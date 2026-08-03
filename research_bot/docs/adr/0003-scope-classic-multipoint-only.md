# First-release scope: BR/EDR Classic Bluetooth Multipoint only

Considered BR/EDR + LE pairing broadly (both have some existing validated work: the SAPIC+
model is BR/EDR, the harness has validated both a BR/EDR pairing probe and an LE pairing probe).
User narrowed this further: the focus, and the final goal for this design session, is
specifically **Classic Bluetooth Multipoint** (BR/EDR, MPMD/MPSD arrangements per MPS 1.0) — the
exact scenario `model/classic-audio-multipoint.spthy` already covers, not BR/EDR pairing in
general and not LE.

This means: the Phase 0 corpus, model templates, and harness capability mapping for the first
release all scope to Classic Multipoint specifically. LE pairing work already validated in
`research_bot/harness/` (the Govee probe) stays in the repo but is out of first-release scope for
the bot design — it was a capability validation exercise, not multipoint-relevant.

Revised: BR/EDR single-device pairing-security checks (association model, key size,
authentication — the XM4-style probe) are explicitly *in* scope alongside multipoint
arbitration testing, since they're BR/EDR and exercise the same target devices under
multipoint use. Only the LE pairing path is excluded.
