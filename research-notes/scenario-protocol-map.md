# Scenario and protocol map

## Main conclusion

Bluetooth does not define one general Classic Audio multipoint-switching protocol. The headphones keep independent links to each source. Their firmware selects the active source and coordinates each standardized profile.

MPS 1.0 defines a Multiple Profiles Multiple Devices (MPMD) arrangement. In that arrangement, the middle device connects to several devices concurrently. The other devices need not know that they are part of a multi-device setup (MPS 3.1).

MPS covers HFP call preemption across devices. Its pause-to-suspend scenario applies only to a Multiple Profiles Single Device (MPSD) pair (MPS 4.1.12). It does not specify a general policy for switching between two media sources.

The reported behavior is probably on the Classic path unless all three products support LE Audio for media.

## Classic Audio map

```text
video application
  -> AVRCP: media control and playback status
  -> GAVDP/AVDTP: stream start and suspend
  -> A2DP: audio role and codec rules
  -> L2CAP: AVCTP PSM 0x0017 and AVDTP PSM 0x0019
  -> BR/EDR ACL link
  -> HCI events in the host capture
```

AVRCP can carry a Pause command and a playback-status notification. AVDTP controls the actual audio stream. A2DP defines the source and sink roles but delegates stream control to GAVDP and AVDTP.

## LE Audio map

```text
video application
  -> MCS/MCP: media state and Pause opcode
  -> CAP: context and coordinated audio procedures
  -> BAP: unicast stream procedures
  -> PACS: supported and available audio contexts
  -> ASCS: per-client Audio Stream Endpoint state
  -> CIS over an LE ACL link
  -> HCI and ATT traffic in the host capture
```

CSIP coordinates members of a set, such as the left and right earbuds. It does not coordinate two source devices.

## Expected pause sequence

### Classic Audio

1. The tablet application pauses playback.
2. AVRCP may show Pause or `EVENT_PLAYBACK_STATUS_CHANGED` with Paused (`0x02`).
3. The tablet or headphones sends `AVDTP_SUSPEND` (`0x09`).
4. Both AVDTP stream endpoints move from Streaming to Open.
5. The AVDTP and AVCTP signaling sessions can remain connected.
6. The headphones can then select or resume the laptop stream.

AVDTP Start (`0x07`) changes Open to Streaming. Close (`0x08`) releases the stream. Abort (`0x0A`) recovers from an error (AVDTP 6.4 and 8.5).

### LE Audio

1. The tablet changes MCS Media State from Playing to Paused.
2. The tablet removes the Media streaming context or terminates its audio stream.
3. The headphones make the Media context available to the other source.
4. The other source enables its ASE and starts its CIS stream.

MCS does not define a direct mapping from media state to audio-stream state (MCS 3.17). CAP supplies guidance, but the switching policy still depends on implementations.

## Failure boundary

**Inference:** A pause does not require a baseband disconnect on either path. Repeated HCI connection and disconnection events indicate a connection-manager loop. They are not normal stream suspension.

The first unwanted event after Pause is the most useful boundary:

- `AVDTP_CLOSE` or `AVDTP_ABORT`: the Classic stream manager escalated past suspend.
- L2CAP channel teardown without Close: a profile or host connection manager forced teardown.
- HCI Disconnect with reason `0x16`: the local host ended the ACL link.
- HCI Disconnect with reason `0x13`: the remote device ended the ACL link.
- Timeout reasons: link loss, failed paging, or recovery activity may be involved.
- LE ASE Release before ACL loss: a client or server intentionally released the stream.
- LE ACL loss before ASE Release: ASCS cleanup follows transport loss.

## Scope of each capture

Each host records only its own controller traffic. A tablet capture can show tablet-to-headphones traffic. A laptop capture can show laptop-to-headphones traffic. A phone that is not connected cannot record either connection.

Use captures from both active sources when possible. Align them with a spoken marker, button event, or exact wall-clock time.
