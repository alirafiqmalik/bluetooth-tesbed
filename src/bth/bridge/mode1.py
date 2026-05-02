"""Mode 1 testbed: multiple centrals connecting to a single peripheral.

In CI, all transports are MOCK so the entire test runs in-process with no
hardware. On a real bench, replace the mock TransportSpecs with USB specs and
the builder will route each central through its own HCI dongle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bumble.core import PhysicalTransport
from bumble.device import Device
from bumble.host import Host

from bth.bridge.observer import HciObserver
from bth.bridge.transport import MockRfMedium, TransportKind, TransportSpec
from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import FakeClock
from bth.observability.event_log import EventLog

# Default BD addresses assigned to the well-known central names.
_CENTRAL_ADDRESSES: dict[str, str] = {
    "laptop1": "F0:F0:F0:F0:F0:10",
    "phone":   "F0:F0:F0:F0:F0:11",
    "phone2":  "F0:F0:F0:F0:F0:12",
}

# Fallback addresses for names not in the table above.
_FALLBACK_ADDRESS_BASE = 0xF0F0F0F0F013


@dataclass
class Mode1Testbed:
    """Holds every runtime object for a Mode 1 multi-central session."""

    work_dir: Path
    clock: Any
    event_log: EventLog
    centrals: list[Node]
    peripheral_address: str
    link: Any = None  # None in Mode 1; attacker link goes here in Mode 2

    # Private: bumble Device objects keyed by central name.
    _bumble_centrals: dict[str, Device] = field(default_factory=dict)
    _btsnoop_writers: dict[str, BtsnoopWriter] = field(default_factory=dict)
    _observers: dict[str, HciObserver] = field(default_factory=dict)
    _mock_peripheral_device: Any = None

    async def connect_all(self) -> None:
        """Connect every central Device to the mock peripheral."""
        for node in self.centrals:
            dev = self._bumble_centrals[node.name]
            try:
                await dev.connect(self.peripheral_address, transport=PhysicalTransport.BR_EDR)
                self.event_log.emit(
                    "connection.attempt.success",
                    node=node.name,
                    peer=self.peripheral_address,
                )
            except Exception as exc:
                self.event_log.emit(
                    "connection.attempt.failure",
                    node=node.name,
                    peer=self.peripheral_address,
                    reason=str(exc),
                )

    async def shutdown(self) -> None:
        """Power off all devices, close btsnoop files, and close the event log."""
        for dev in self._bumble_centrals.values():
            try:
                await dev.power_off()
            except Exception:
                pass
        if self._mock_peripheral_device is not None:
            try:
                await self._mock_peripheral_device.power_off()
            except Exception:
                pass
        for writer in self._btsnoop_writers.values():
            writer.close()
        self.event_log.close()


async def build_mode1_testbed(
    *,
    peripheral_address: str,
    central_transports: dict[str, TransportSpec],
    work_dir: Path,
) -> Mode1Testbed:
    """Build and return a powered-on Mode1Testbed.

    All transports must be MOCK for CI usage. Real-hardware transports
    require physical HCI adapters and are not handled here yet.
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    clock = FakeClock()
    event_log = EventLog(path=work_dir / "events.jsonl", clock=clock)

    all_mock = all(
        spec.kind is TransportKind.MOCK for spec in central_transports.values()
    )
    if not all_mock:
        raise NotImplementedError("real-hardware transports not supported in Mode 1 yet")

    mock_rf = MockRfMedium()

    # Build the mock peripheral so the centrals have something to connect to.
    peri_ctrl = mock_rf.make_controller("mock-peripheral-ctrl", address=peripheral_address)
    peri_host = Host(controller_source=peri_ctrl, controller_sink=peri_ctrl)
    peri_dev = Device(name="mock-peripheral", host=peri_host)
    peri_dev.classic_enabled = True
    peri_dev.le_enabled = False
    await peri_dev.power_on()

    # Assign addresses to central names not already in the lookup table.
    fallback_offset = 0
    name_to_address: dict[str, str] = {}
    for name in central_transports:
        if name in _CENTRAL_ADDRESSES:
            name_to_address[name] = _CENTRAL_ADDRESSES[name]
        else:
            addr_int = _FALLBACK_ADDRESS_BASE + fallback_offset
            fallback_offset += 1
            name_to_address[name] = ":".join(
                f"{(addr_int >> (8 * i)) & 0xFF:02X}" for i in range(5, -1, -1)
            )

    centrals: list[Node] = []
    bumble_centrals: dict[str, Device] = {}
    btsnoop_writers: dict[str, BtsnoopWriter] = {}
    observers: dict[str, HciObserver] = {}

    for name in central_transports:
        addr = name_to_address[name]

        # Build the bumble Device for this central.
        ctrl = mock_rf.make_controller(f"{name}-ctrl", address=addr)
        host = Host(controller_source=ctrl, controller_sink=ctrl)
        dev = Device(name=name, host=host)
        dev.classic_enabled = True
        dev.le_enabled = False

        # Wire up observability before powering on so we capture everything.
        btsnoop_path = work_dir / f"{name}.btsnoop"
        writer = BtsnoopWriter(btsnoop_path, clock=clock)
        obs = HciObserver(device=dev, node_name=name, event_log=event_log, btsnoop=writer)
        obs.attach()

        await dev.power_on()

        node = Node(
            name=name,
            address=addr,
            role=NodeRole.CENTRAL,
            profiles=frozenset(),
            pairing=PairingConfig(io_capability=IoCapability.DISPLAY_YES_NO),
        )

        centrals.append(node)
        bumble_centrals[name] = dev
        btsnoop_writers[name] = writer
        observers[name] = obs

    return Mode1Testbed(
        work_dir=work_dir,
        clock=clock,
        event_log=event_log,
        centrals=centrals,
        peripheral_address=peripheral_address,
        link=None,
        _bumble_centrals=bumble_centrals,
        _btsnoop_writers=btsnoop_writers,
        _observers=observers,
        _mock_peripheral_device=peri_dev,
    )
