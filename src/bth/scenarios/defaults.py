"""Default 4-device scenario builder.

Constructs:
- 1 peripheral (`peripheral`) running `CommonConsumerPolicy`
- 3 centrals (`laptop1`, `phone`, `phone2`)
- 1 shared `AttackerLink` (Mode 0)
- 1 `EventLog` writing to `<work_dir>/events.jsonl`
- 1 btsnoop writer per node

The Testbed handles wiring bumble Devices to the AttackerLink. Phase helpers
(pair_all, connect, a2dp_start, hfp_call, power_cycle) live in the Testbed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from bth.link.attacker_link import AttackerLink
from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import Clock, FakeClock
from bth.observability.event_log import EventLog


@dataclass
class Testbed:
    work_dir: Path
    clock: Clock
    link: AttackerLink
    event_log: EventLog
    nodes: list[Node]
    btsnoops: dict[str, BtsnoopWriter] = field(default_factory=dict)
    bumble_devices: dict[str, object] = field(default_factory=dict)

    @property
    def peripheral(self) -> Node:
        return next(n for n in self.nodes if n.name == "peripheral")

    @property
    def laptop1(self) -> Node:
        return next(n for n in self.nodes if n.name == "laptop1")

    @property
    def phone(self) -> Node:
        return next(n for n in self.nodes if n.name == "phone")

    @property
    def phone2(self) -> Node:
        return next(n for n in self.nodes if n.name == "phone2")

    async def shutdown(self) -> None:
        for w in self.btsnoops.values():
            w.close()
        self.event_log.close()

    async def pair_all(self) -> None:
        from bth.scenarios import timeline
        await timeline.pair_all(self)

    async def connect(self, *centrals):
        from bth.scenarios import timeline
        return await timeline.connect(self, *centrals)

    async def a2dp_start(self, central):
        from bth.scenarios import timeline
        return await timeline.a2dp_start(self, central)

    async def hfp_call(self, central, *, direction):
        from bth.scenarios import timeline
        return await timeline.hfp_call(self, central, direction=direction)

    async def power_cycle_peripheral(self):
        from bth.scenarios import timeline
        return await timeline.power_cycle_peripheral(self)

    def snapshot(self) -> dict:
        from bth.observability.snapshot import take_snapshot
        from bth.scenarios import timeline
        snap = take_snapshot(link=self.link, nodes=self.nodes, event_log=self.event_log)
        snap["active_centrals"] = timeline.active_centrals(self)
        return snap


_DEFAULT_ADDRESSES = {
    "peripheral": "F0:F0:F0:F0:F0:01",
    "laptop1": "F0:F0:F0:F0:F0:10",
    "phone": "F0:F0:F0:F0:F0:11",
    "phone2": "F0:F0:F0:F0:F0:12",
}


async def build_default_testbed(*, work_dir: Path, clock: Clock | None = None) -> Testbed:
    clock = clock or FakeClock()
    work_dir.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240

    event_log = EventLog(path=work_dir / "events.jsonl", clock=clock)
    link = AttackerLink()

    peripheral = Node(
        name="peripheral",
        address=_DEFAULT_ADDRESSES["peripheral"],
        role=NodeRole.PERIPHERAL,
        profiles=frozenset({"A2DP", "AVRCP", "HFP"}),
        pairing=PairingConfig(io_capability=IoCapability.NO_INPUT_NO_OUTPUT),
        policy=CommonConsumerPolicy(),
    )
    centrals = [
        Node(name="laptop1", address=_DEFAULT_ADDRESSES["laptop1"],
             role=NodeRole.CENTRAL, profiles=frozenset({"A2DP", "AVRCP"})),
        Node(name="phone", address=_DEFAULT_ADDRESSES["phone"],
             role=NodeRole.CENTRAL, profiles=frozenset({"A2DP", "AVRCP", "HFP"})),
        Node(name="phone2", address=_DEFAULT_ADDRESSES["phone2"],
             role=NodeRole.CENTRAL, profiles=frozenset({"A2DP", "AVRCP", "HFP"})),
    ]

    btsnoops: dict[str, BtsnoopWriter] = {}
    for n in [peripheral, *centrals]:
        btsnoops[n.name] = BtsnoopWriter(work_dir / f"{n.name}.btsnoop", clock=clock)

    tb = Testbed(
        work_dir=work_dir,
        clock=clock,
        link=link,
        event_log=event_log,
        nodes=[peripheral, *centrals],
        btsnoops=btsnoops,
    )

    link.on_primitive_log(lambda rec: event_log.emit("attacker.primitive", **rec))

    return tb
