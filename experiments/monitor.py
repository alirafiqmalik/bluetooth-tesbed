"""Mode 0 attacker monitor — multipoint scenario with full transcript.

Builds a 2-central + 1-headphone Mode 0 testbed (linux, android, headphone),
runs a pair → connect → A2DP → HFP-call timeline, and writes the attacker's
view to .results/<UTC-timestamp>/:

  - <node>.btsnoop    per-node HCI capture (Wireshark-loadable)
  - events.jsonl      structured testbed events
  - transcript.jsonl  attacker's per-frame + crypto view (source of truth)
  - transcript.txt    human-readable rendering
  - summary.txt       counts, pairings, keys, threat-violation count

The HFP call on `android` is the multipoint handover trigger.

Note on what's captured: Mode 0 with the default testbed (no bumble Devices
wired to the LocalLink) produces policy and crypto *events*, not raw ACL
frames. The transcript reflects this: it captures pairings, encryption
upgrades, and every multipoint policy decision. To get per-frame records,
attach bumble Devices to `tb.link` (this is what Mode 1 / Mode 2 do).

Internal node names match the testbed's hardcoded helpers (peripheral,
laptop1, phone). Friendly names (headphone, linux, android) are applied
in the transcript via name_by_addr; scenario events still reference the
internal names.
"""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path

from bth.link.attacker_link import AttackerLink
from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import Clock, FakeClock
from bth.observability.event_log import EventLog
from bth.observability.transcript import TranscriptRecorder
from bth.scenarios import timeline
from bth.scenarios.defaults import Testbed

# Internal node names match what the testbed's helpers expect
# (Testbed.peripheral / .laptop1 / .phone do name-based lookups). The
# friendly names "headphone", "linux", "android" are applied in the
# transcript via name_by_addr.
NODES = [
    ("peripheral", "F0:F0:F0:F0:F0:01", "headphone"),
    ("laptop1",    "F0:F0:F0:F0:F0:10", "linux"),
    ("phone",      "F0:F0:F0:F0:F0:11", "android"),
]
ADDR_TO_FRIENDLY = {addr: friendly for _, addr, friendly in NODES}


def _build_testbed(work_dir: Path, clock: Clock) -> Testbed:
    work_dir.mkdir(parents=True, exist_ok=True)
    event_log = EventLog(path=work_dir / "events.jsonl", clock=clock)
    link = AttackerLink()

    peripheral = Node(
        name="peripheral",
        address=NODES[0][1],
        role=NodeRole.PERIPHERAL,
        profiles=frozenset({"A2DP", "AVRCP", "HFP"}),
        pairing=PairingConfig(io_capability=IoCapability.NO_INPUT_NO_OUTPUT),
        policy=CommonConsumerPolicy(),
    )
    centrals = [
        Node(name="laptop1", address=NODES[1][1], role=NodeRole.CENTRAL,
             profiles=frozenset({"A2DP", "AVRCP"})),
        Node(name="phone", address=NODES[2][1], role=NodeRole.CENTRAL,
             profiles=frozenset({"A2DP", "AVRCP", "HFP"})),
    ]

    # btsnoop files are written under the friendly name so they're easier
    # to identify in .results/ alongside the transcript.
    name_to_friendly = {n[0]: n[2] for n in NODES}
    btsnoops = {
        n.name: BtsnoopWriter(
            work_dir / f"{name_to_friendly[n.name]}.btsnoop", clock=clock
        )
        for n in [peripheral, *centrals]
    }

    tb = Testbed(
        work_dir=work_dir, clock=clock, link=link, event_log=event_log,
        nodes=[peripheral, *centrals], btsnoops=btsnoops,
    )
    link.on_primitive_log(lambda rec: event_log.emit("attacker.primitive", **rec))
    return tb


async def _pair_all(tb: Testbed) -> None:
    """Pair every central with the peripheral.

    Reimplemented inline because `timeline.pair_all` is hardcoded to the
    default (laptop1/phone/phone2) topology.
    """
    p = next(n for n in tb.nodes if n.role == NodeRole.PERIPHERAL)
    for c in [n for n in tb.nodes if n.role == NodeRole.CENTRAL]:
        tb.link.protection.on_pairing_complete((p.address, c.address), authenticated=True)
        tb.link.protection.on_encryption_enabled((p.address, c.address))
        tb.event_log.emit("pairing.complete", peripheral=p.name, central=c.name,
                          authenticated=True)


async def main(work_dir: Path | None = None) -> Path:
    run_id = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%S")
    if work_dir is None:
        work_dir = Path(".results") / run_id
    work_dir.mkdir(parents=True, exist_ok=True)

    clock = FakeClock()
    tb = _build_testbed(work_dir, clock)

    recorder = TranscriptRecorder(
        work_dir, tb.link, tb.event_log, ADDR_TO_FRIENDLY, run_id=run_id,
    )
    tb.event_log.subscribe(recorder.on_event)

    laptop1 = next(n for n in tb.nodes if n.name == "laptop1")
    phone = next(n for n in tb.nodes if n.name == "phone")

    try:
        await _pair_all(tb)
        await timeline.connect(tb, laptop1)
        await timeline.connect(tb, phone)
        await timeline.a2dp_start(tb, laptop1)
        await timeline.hfp_call(tb, phone, direction="MO")
    finally:
        recorder.close()
        await tb.shutdown()

    print(f"Run complete: {work_dir}")
    return work_dir


if __name__ == "__main__":
    asyncio.run(main())
