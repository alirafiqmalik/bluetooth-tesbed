# LE Audio specification notes

Use these notes only when the tablet and headphones negotiate LE Audio. A Bluetooth LE connection alone does not prove that media uses LE Audio.

## MCS 1.0.1 and MCP 1.0

- MCS 3.17 defines Inactive, Playing, Paused, and Seeking media states.
- Paused has value `0x02`.
- MCS 3.18 defines Media Control Point opcodes. Pause is `0x02`.
- MCP 4.5.22 reads Media State.
- MCP 4.5.24 writes Pause to the Media Control Point.

MCS 3.17 states that media-player states do not define audio-stream states. Their relationship is left to the implementation. This boundary is a likely source of different vendor behaviors.

## CAP 1.0.1

- Section 7.1 uses Context Type values to describe each stream's use case.
- An Acceptor can prioritize a call from one Initiator over media from another.
- The Initiator reads Available Audio Contexts before it starts a use case.
- Section 7.1.2.1 maps Playing, Paused, and Seeking to the Media context.

When paused without media audio, CAP says the Initiator should remove the Media context or terminate its streams. This action lets the Acceptor prioritize streams from other sources.

CAP describes the coordination signals. It does not mandate one universal multipoint priority policy.

## BAP 1.0.2 and PACS 1.0.2

- BAP 5.5 defines Available Audio Contexts discovery.
- BAP uses ASCS operations to enable, disable, and release unicast streams.
- PACS publishes supported and available contexts.

Important UUIDs from Assigned Numbers:

- Audio Stream Control Service: `0x184E`.
- Media Control Service: `0x1848`.
- Generic Media Control Service: `0x1849`.
- Published Audio Capabilities Service: `0x1850`.
- Sink ASE: `0x2BC4`.
- Source ASE: `0x2BC5`.
- ASE Control Point: `0x2BC6`.
- Media State: `0x2BA3`.
- Media Control Point: `0x2BA4`.
- Available Audio Contexts: `0x2BCD`.
- Supported Audio Contexts: `0x2BCE`.

## ASCS 1.0.1

Section 3.1 defines these ASE states:

- Idle `0x00`.
- Codec Configured `0x01`.
- QoS Configured `0x02`.
- Enabling `0x03`.
- Streaming `0x04`.
- Disabling `0x05` for a Source ASE only.
- Releasing `0x06`.

Section 3.2 distinguishes transport failures:

- CIS link loss from Streaming or Disabling changes the ASE to QoS Configured.
- LE ACL link loss from any state changes the ASE to Releasing.

Section 4.1 requires separate ASE values for each client. A change exposed to one client does not change the value exposed to another client. Therefore, capture and label both source connections.

## TMAP 1.0.1, CSIP 1.1, and VCP 1.0

- TMAP combines CAP, BAP, MCP, CSIP, and VCP roles for telephony and media.
- TMAP 3.6.1 requires support for Play and Pause on an MCP Server.
- TMAP 3.5.3 discusses user permission when coordinated audio uses multiple devices.
- CSIP coordinates set members, such as two earbuds.
- VCP controls volume and is not a primary stream-switching mechanism.

TMAP multi-stream synchronization mainly concerns coordinated sinks in one audio configuration. It is not a general arbitration protocol for two unrelated media sources.
