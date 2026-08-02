# Classic Audio specification notes

## A2DP 1.4.1

- Sections 2.2 and 2.3 define Source and Sink roles.
- Section 2.3 says synchronized point-to-multipoint distribution is not supported.
- Section 3.1 uses GAVDP and AVDTP to set up the audio stream.
- Section 3.2 requires the stream to be in the Streaming state before media packets are sent.

This limitation does not prevent headphones from keeping two independent A2DP connections. It means A2DP does not define one synchronized stream from one source to several sinks.

## GAVDP 1.3

- Section 3 exposes Idle, Open, and Streaming states.
- Start changes Open to Streaming (3.1.2).
- Suspend changes Streaming to Open (3.1.4).
- Release returns the stream to Idle (3.1.3).
- A configuration change requires suspension first (3.1.5).

The Open state is important. It permits a paused stream to retain its configured transport without sending media.

## AVDTP 1.3

- Section 6.4 defines Start, Close, Suspend, and Abort.
- Section 6.12 permits either device to start a stream.
- Section 6.13 defines Close and transport-channel release.
- Section 6.14 changes both endpoints from Streaming to Open after Suspend.
- Section 8.5 assigns signal IDs: Start `0x07`, Close `0x08`, Suspend `0x09`, and Abort `0x0A`.
- Section 9.11 discusses state inconsistency and signaling-message loss.

The specification recommends a reliable signaling channel. Abort or retransmission can recover inconsistent endpoint states. A repeated Abort, Close, and Open sequence would suggest state-recovery churn.

## AVRCP 1.6.3

- Section 4.4.1 defines Pass Through commands from Controller to Target.
- Pause is an optional Category 1 Pass Through operation.
- Section 6.7.1 assigns playback status Paused the value `0x02`.
- Section 6.7.2 defines `RegisterNotification` and changed notifications.
- `EVENT_PLAYBACK_STATUS_CHANGED` has event ID `0x01`.

AVRCP media state and AVDTP stream state are separate. A valid trace can show AVRCP Paused followed by AVDTP Suspend.

## AVCTP 1.4

- AVCTP transports AVRCP control commands and responses.
- Section 4.2 permits one AVCTP connection per PSM on each ACL link.
- Section 6.1 defines connection handling and profile registration.
- Section 11.2.3 defines a request to disconnect an existing control channel.

An AVCTP control-channel disconnect is distinct from an AVDTP stream suspension and an ACL disconnect.

## MPS 1.0

- Section 3.1 defines support for concurrent device connections.
- Section 4.1 covers interactions among HFP, A2DP, and AVRCP.
- Section 4.1.8 covers call termination with HFP on one device and media on another.
- Section 4.1.12 requires AVDTP suspension after an AVRCP Pause for one device pair.
- Section 5.2.2 recommends the profile connection and disconnection order.

MPS recommends connecting HFP first, A2DP signaling next, and AVRCP last. It recommends the reverse order for disconnection. It also says AVRCP Target must not automatically disconnect A2DP when AVRCP disconnects.

The MPS pause scenario starts with AVDTP Streaming and established AVCTP. It ends with the MPS AVP Suspension Procedure. No ACL disconnection is part of that sequence.

## HFP 1.10

- Section 4.11 requires a Service Level Connection before HFP audio setup.
- Section 4.12 releases the synchronous audio connection.
- HFP call audio can preempt A2DP media in the MPS scenarios.

Check HFP in a media-only failure because the headphones can keep an HFP connection to the other device. A false call-state transition could trigger the media-preemption path.

## Core 6.3 and Assigned Numbers

Useful HCI events from Core Volume 4, Part E:

- Connection Complete, event `0x03` (7.7.3).
- Disconnection Complete, event `0x05` (7.7.5).

Useful status or reason codes from Core Volume 1, Part F:

- `0x04`: Page Timeout.
- `0x08`: Connection Timeout.
- `0x09`: Connection Limit Exceeded.
- `0x13`: Remote User Terminated Connection.
- `0x16`: Connection Terminated by Local Host.

Useful L2CAP Protocol/Service Multiplexers from Assigned Numbers:

- AVCTP control: `0x0017`.
- AVDTP: `0x0019`.
- AVCTP browsing: `0x001B`.

Track the ACL handle and peer address together. Handle values can be reused after a disconnect.
