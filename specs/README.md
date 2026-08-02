# Bluetooth specification set

These documents define the standardized parts of the multipoint audio scenario.
Each abbreviation directory contains the official Bluetooth SIG PDF as `specification.pdf`.

Bluetooth does not define one general Classic Audio multipoint protocol.
Consumer headphones usually maintain separate connections and apply vendor switching policy.

## Classic Audio and common layers

| Directory | Document | Version | Relevance |
|---|---|---:|---|
| `CORE` | Bluetooth Core Specification | 6.3 | HCI, ACL, L2CAP, SDP, security, BR/EDR, and LE transport |
| `ASSIGNED-NUMBERS` | Bluetooth Assigned Numbers | current download | UUIDs, status codes, context values, and identifiers |
| `A2DP` | Advanced Audio Distribution Profile | 1.4.1 | Classic high-quality media audio roles and codec requirements |
| `GAVDP` | Generic A/V Distribution Profile | 1.3 | Stream setup and AVDTP procedures used by A2DP |
| `AVDTP` | A/V Distribution Transport Protocol | 1.3 | Stream negotiation, start, suspend, close, and media transport |
| `AVCTP` | A/V Control Transport Protocol | 1.4 | Transport for AVRCP commands, responses, and notifications |
| `AVRCP` | Audio/Video Remote Control Profile | 1.6.3 | Play, pause, playback status, metadata, and volume control |
| `HFP` | Hands-Free Profile | 1.10 | Call audio and service-level connections that can preempt media |
| `MPS` | Multi-Profile Specification | 1.0 | Interactions between profiles on connected devices |

## LE Audio path

| Directory | Document | Version | Relevance |
|---|---|---:|---|
| `BAP` | Basic Audio Profile | 1.0.2 | LE unicast stream discovery, configuration, and control |
| `CAP` | Common Audio Profile | 1.0.1 | Coordinated start, update, and stop procedures |
| `ASCS` | Audio Stream Control Service | 1.0.1 | Audio Stream Endpoint state machine and control operations |
| `PACS` | Published Audio Capabilities Service | 1.0.2 | Codec capabilities, audio locations, and available contexts |
| `MCP` | Media Control Profile | 1.0 | Client procedures for controlling a media player |
| `MCS` | Media Control Service | 1.0.1 | Media state and control-point characteristic behavior |
| `TMAP` | Telephony and Media Audio Profile | 1.0.1 | Interoperable LE telephony and media role combinations |
| `CSIP` | Coordinated Set Identification Profile | 1.1 | Coordination of earbud set members, not source-device multipoint |
| `VCP` | Volume Control Profile | 1.0 | LE volume control procedures |

## Official source pages

- CORE: https://www.bluetooth.com/specifications/specs/core-specification-6-3/
- Assigned Numbers: https://www.bluetooth.com/specifications/assigned-numbers/
- A2DP: https://www.bluetooth.com/specifications/specs/advanced-audio-distribution-profile/
- GAVDP: https://www.bluetooth.com/specifications/specs/generic-a-v-distribution-profile-1-3/
- AVDTP: https://www.bluetooth.com/specifications/specs/a-v-distribution-transport-protocol-1-3/
- AVCTP: https://www.bluetooth.com/specifications/specs/a-v-control-transport-protocol-1-4/
- AVRCP: https://www.bluetooth.com/specifications/specs/a-v-remote-control-profile/
- HFP: https://www.bluetooth.com/specifications/specs/hands-free-profile-1-10/
- MPS: https://www.bluetooth.com/specifications/specs/multi-profile-specification-1-0/
- BAP: https://www.bluetooth.com/specifications/specs/basic-audio-profile-1-0-2/
- CAP: https://www.bluetooth.com/specifications/specs/common-audio-profile-1-0-1/
- ASCS: https://www.bluetooth.com/specifications/specs/audio-stream-control-service-1-0-1/
- PACS: https://www.bluetooth.com/specifications/specs/published-audio-capabilities-service-1-0-2/
- MCP: https://www.bluetooth.com/specifications/specs/media-control-profile/
- MCS: https://www.bluetooth.com/specifications/specs/media-control-service-1-0-1/
- TMAP: https://www.bluetooth.com/specifications/specs/telephony-and-media-audio-profile-1-0-1/
- CSIP: https://www.bluetooth.com/specifications/specs/coordinated-set-identification-profile-1-1/
- VCP: https://www.bluetooth.com/specifications/specs/volume-control-profile-1-0/

Downloaded on 2026-08-01. Bluetooth SIG can replace or withdraw adopted specifications.
