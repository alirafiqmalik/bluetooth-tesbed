# Protocol model

This directory is reserved for state-machine and timing models derived from captures and specifications.

The initial model must distinguish each source ACL connection.
It must also separate media control state from audio transport state.

## Files

- `classic-audio-multipoint.spthy`: SAPIC+ protocol-only model (no lemmas) of the
  Classic Audio path (AVRCP/AVCTP, GAVDP/AVDTP, HCI) for the tablet+laptop+headphones
  multipoint scenario in `.temp/`. Distinguishes each source's ACL connection and
  keeps AVRCP/media-control state separate from AVDTP/audio-transport state. LE Audio
  (MCS/MCP/CAP/BAP/ASCS) is not modeled yet.
