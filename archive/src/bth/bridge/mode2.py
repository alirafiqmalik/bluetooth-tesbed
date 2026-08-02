"""Mode 2 testbed — single peripheral under test, mock central, no attacker.

Mode 2 focuses on the peripheral device itself. There is no AttackerLink;
traffic flows over a plain MockRfMedium. The mock central acts as a benign
host so we can exercise peripheral firmware behavior and policy logic.

Fault hooks let tests make the peripheral misbehave deliberately — useful for
negative-path acceptance coverage.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bumble.core import PhysicalTransport
from bumble.device import Device
from bumble.host import Host

from bth.bridge.observer import HciObserver
from bth.bridge.transport import MockRfMedium, TransportKind, TransportSpec
from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import FakeClock
from bth.observability.event_log import EventLog

_PERIPHERAL_ADDRESS = "F0:F0:F0:F0:F0:01"
_MOCK_CENTRAL_ADDRESS = "F0:F0:F0:F0:F0:FF"

# Type alias for fault hooks: async callable, returns bool (True = suppress).
_FaultHook = Callable[..., Coroutine[Any, Any, bool]]


@dataclass
class Mode2Testbed:
    work_dir: Path
    clock: FakeClock
    event_log: EventLog
    peripheral_node: Node
    link: Any | None = None  # always None in Mode 2; present so tests can assert

    # Private fields populated by the builder.
    _peripheral_device: Device | None = field(default=None, repr=False)
    _mock_central_device: Device | None = field(default=None, repr=False)
    _peripheral_btsnoop: BtsnoopWriter | None = field(default=None, repr=False)
    _observer: HciObserver | None = field(default=None, repr=False)
    _fault_hooks: dict[str, list[_FaultHook]] = field(
        default_factory=lambda: defaultdict(list), repr=False
    )

    async def connect_mock_central(self) -> None:
        """Connect the mock central to the peripheral and emit a log event."""
        assert self._mock_central_device is not None
        assert self._peripheral_device is not None
        await self._mock_central_device.connect(
            self._peripheral_device.public_address,
            transport=PhysicalTransport.BR_EDR,
        )
        self.event_log.emit(
            "connection.established",
            node="mock-central",
            peer=str(self._peripheral_device.public_address),
            transport="BR/EDR",
        )

    def register_fault_hook(self, event: str, hook: _FaultHook) -> None:
        """Register an async fault hook for a named peripheral event.

        Supported event names:
        - "on_connection_request": fires when the peripheral receives an
          incoming connection request from a central.

        The hook receives the same positional/keyword arguments bumble passes
        to the underlying event listener. Return True to signal suppression
        intent (suppression is advisory; bumble still completes the handshake).
        """
        self._fault_hooks[event].append(hook)

        if event == "on_connection_request":
            dev = self._peripheral_device
            assert dev is not None

            # In the mock medium, bumble completes BR/EDR connections without
            # emitting "connection_request" on the peripheral (that event only
            # fires in a real page-scan scenario). The closest analog is the
            # "connection" event on the peripheral, which fires as soon as the
            # central's connect() call completes and the peripheral accepts.
            # We wire the fault hook there so tests can observe and record
            # call-site behavior even in CI.
            def _listener(*args: Any, **kwargs: Any) -> None:
                # Schedule the async hook on the running event loop. We don't
                # await here because bumble listeners are synchronous.
                loop = asyncio.get_event_loop()

                async def _run() -> None:
                    result = await hook(*args, **kwargs)
                    self.event_log.emit(
                        "fault_hook.fired",
                        event=event,
                        suppressed=result,
                    )

                loop.create_task(_run())

            dev.on("connection", _listener)

    async def shutdown(self) -> None:
        """Power off devices, close btsnoop, and close the event log."""
        if self._peripheral_device is not None:
            try:
                await self._peripheral_device.power_off()
            except Exception:
                pass
        if self._mock_central_device is not None:
            try:
                await self._mock_central_device.power_off()
            except Exception:
                pass
        if self._peripheral_btsnoop is not None:
            self._peripheral_btsnoop.close()
        self.event_log.close()


async def build_mode2_testbed(
    *,
    peripheral_transport: TransportSpec,
    work_dir: Path,
    peripheral_address: str = _PERIPHERAL_ADDRESS,
    mock_central_address: str = _MOCK_CENTRAL_ADDRESS,
) -> Mode2Testbed:
    """Build a Mode 2 testbed from a TransportSpec.

    Only MOCK transport is supported today. Real-hardware transport requires
    bumble's open_transport() path (not yet wired here).
    """
    if peripheral_transport.kind is not TransportKind.MOCK:
        raise NotImplementedError(
            f"Mode2Testbed only supports MOCK transport; got {peripheral_transport.kind}"
        )

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    clock = FakeClock()

    # Event log shared by all parties in this testbed.
    event_log = EventLog(work_dir / "events.jsonl", clock)

    # btsnoop capture for the peripheral side.
    peripheral_btsnoop = BtsnoopWriter(work_dir / "peripheral.btsnoop", clock)

    # Build the peripheral Node (pure config; used by the observer and stored
    # on the testbed for caller inspection).
    peripheral_node = Node(
        name="peripheral",
        address=peripheral_address,
        role=NodeRole.PERIPHERAL,
        profiles=frozenset({"A2DP"}),
        pairing=PairingConfig(io_capability=IoCapability.NO_INPUT_NO_OUTPUT),
        policy=CommonConsumerPolicy(),
    )

    # Create the shared RF medium and both controllers.
    medium = MockRfMedium()
    peripheral_ctrl = medium.make_controller("peripheral-ctrl", address=peripheral_address)
    mock_central_ctrl = medium.make_controller("mock-central-ctrl", address=mock_central_address)

    # Wrap controllers in bumble Hosts and Devices.
    peripheral_host = Host(controller_source=peripheral_ctrl, controller_sink=peripheral_ctrl)
    peripheral_dev = Device(name="peripheral", host=peripheral_host)
    peripheral_dev.classic_enabled = True
    peripheral_dev.le_enabled = False

    mock_central_host = Host(
        controller_source=mock_central_ctrl, controller_sink=mock_central_ctrl
    )
    mock_central_dev = Device(name="mock-central", host=mock_central_host)
    mock_central_dev.classic_enabled = True
    mock_central_dev.le_enabled = False

    await peripheral_dev.power_on()
    await mock_central_dev.power_on()

    # Attach the observer to the peripheral so events flow into the log.
    observer = HciObserver(
        device=peripheral_dev,
        node_name="peripheral",
        event_log=event_log,
        btsnoop=peripheral_btsnoop,
    )
    observer.attach()

    return Mode2Testbed(
        work_dir=work_dir,
        clock=clock,
        event_log=event_log,
        peripheral_node=peripheral_node,
        link=None,
        _peripheral_device=peripheral_dev,
        _mock_central_device=mock_central_dev,
        _peripheral_btsnoop=peripheral_btsnoop,
        _observer=observer,
        _fault_hooks=defaultdict(list),
    )
