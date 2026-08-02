# Specification research notes

These notes map the Bluetooth specifications to the reported multipoint failure.

Scenario: headphones connect to a laptop and a tablet. Pausing tablet video causes repeated Bluetooth disconnections and reconnections.

- [scenario-protocol-map.md](scenario-protocol-map.md) explains protocol scope and the expected sequence.
- [classic-audio-notes.md](classic-audio-notes.md) covers the likely A2DP and AVRCP path.
- [le-audio-notes.md](le-audio-notes.md) covers the LE Audio alternative.
- [capture-analysis-checklist.md](capture-analysis-checklist.md) lists packets and failure signatures to find.

The extracted PDF text is in `spec-text/`. Download support pages and preserved Python caches are also temporary research artifacts.

Normative terms retain their meanings from the specifications. Statements marked **Inference** are diagnostic conclusions, not Bluetooth requirements.
