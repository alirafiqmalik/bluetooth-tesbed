# Capture analysis checklist

## Capture requirements

Record on every source with a headphone connection. A third phone cannot observe the tablet-to-headphones or laptop-to-headphones packets.

For the reported case, collect these artifacts:

- Tablet Android bugreport or HCI snoop log.
- Laptop HCI capture and Bluetooth service log.
- Exact headphone model and firmware version.
- Tablet and laptop Bluetooth addresses, if privacy settings permit.
- A timestamp for Pause and each audible reconnection.
- A control run with only the tablet connected.
- A failure run with both sources connected.

Do not publish captures without review. They can contain device addresses, names, phone data, and media metadata.

## Classic Audio display filters

Start with these Wireshark filters. Field availability depends on the Wireshark version and capture encapsulation.

```text
bthci_evt.code == 0x03 || bthci_evt.code == 0x05
btavdtp
btavrcp
btl2cap.psm == 0x0017 || btl2cap.psm == 0x0019 || btl2cap.psm == 0x001b
```

Also inspect HCI commands that create, accept, and disconnect connections. Map each connection handle to its peer address before following profile packets.

## LE Audio display targets

Filter for ATT traffic and inspect these UUIDs:

```text
0x184e  ASCS
0x1848  MCS
0x1849  GMCS
0x1850  PACS
0x2bc4  Sink ASE
0x2bc5  Source ASE
0x2bc6  ASE Control Point
0x2ba3  Media State
0x2ba4  Media Control Point
0x2bcd  Available Audio Contexts
```

Also inspect LE CIS Established, Disconnected, and ACL connection events.

## Timeline worksheet

Create one row for every state-changing packet:

| Time | Recording host | Peer | ACL handle | Layer | Operation | Result/reason | Derived state |
|---|---|---|---:|---|---|---|---|
| T0 | tablet | headphones | ... | AVRCP/MCS | Pause | accepted | media paused |
| T1 | tablet | headphones | ... | AVDTP/ASCS | Suspend/Disable | ... | stream inactive |
| T2 | ... | ... | ... | HCI | Disconnect | reason ... | ACL down |
| T3 | ... | ... | ... | HCI | Connection Complete | status ... | ACL up/down |

Merge both host timelines by timestamp. If clocks differ, align them with the Pause action and a known connection event.

## Questions for the failing trace

1. Which host or controller sends the first disconnect command?
2. Does AVDTP Suspend succeed before any teardown?
3. Does AVRCP show one Pause or repeated Pause and Play commands?
4. Does the stream use Close or Abort instead of remaining Open?
5. Does HFP change state without a real call?
6. Does the same ACL reason repeat in each cycle?
7. Does the reconnect target the headphones or another wearable?
8. Does the laptop start its stream before the tablet finishes suspension?
9. For LE Audio, does Media State change before the ASE changes?
10. For LE Audio, does the CIS fail while the LE ACL remains up?

## Interpretation patterns

- Pause, accepted Suspend, stable ACL: normal Classic stream suspension.
- Pause, Suspend, immediate local-host disconnect: host connection policy likely escalated the pause.
- Pause, Close or Abort, reconnect: repeated AVDTP state recovery or profile teardown.
- Repeated Page Timeout without a successful connection: a host is repeatedly paging an unavailable device.
- Remote-user termination on both source captures: inspect headphone switching policy.
- Different initiators on alternating cycles: both hosts possibly compete to reclaim the active stream.
- LE CIS loss with stable ACL: audio transport failed, but the device link survived.
- LE ACL loss followed by ASE Releasing: transport loss caused required ASCS cleanup.

These patterns are diagnostic inferences. Confirm them against the complete sequence and both endpoints.
