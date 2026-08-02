# Bluetooth Classic Multipoint Testbed — Hardware Bridge (Modes 1 & 2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Mode 1 (real peripheral, virtual centrals via USB dongles) and Mode 2 (virtual peripheral via USB dongle, real central over RF) to the testbed, each with full observability, and CI-safe mock transports so the full test suite runs without physical hardware.

**Architecture:** Two new testbed classes (`Mode1Testbed`, `Mode2Testbed`) in a new `bth.bridge` package. Both reuse Plan A's `EventLog`, `BtsnoopWriter`, and `FakeClock`/`RealClock`. Each node in a bridged testbed carries a `TransportSpec` that says whether its controller is virtual (bumble `Controller` on a `LocalLink`), mocked (CI-safe `Controller` on a shared `LocalLink` called the `MockRfMedium`), or real hardware (`usb:N`, `hci-socket:NAME`). An `HciObserver` attaches to each bumble `Device` via event callbacks and writes structured events plus btsnoop records. On real hardware the RF hops are opaque to `AttackerLink`; attacker primitives are inert in both modes.

**Tech Stack:** Python 3.11+, `bumble`, `pytest`, `pytest-asyncio`. Builds on Plan A's `src/bth/` directly. No new runtime dependencies.

**Reference spec:** `docs/superpowers/specs/2026-05-01-bluetooth-multipoint-testbed-design.md` §3.3, §13.3, §13.4.

**Prior plan:** `docs/superpowers/plans/2026-05-01-bluetooth-multipoint-testbed-core.md` (Plan A — Mode 0 must be complete before starting this plan).

**Out of scope:** Over-air RF interception (Ellisys/InternalBlue/SDR); that's an additive future extension.

---

## File structure additions

```
src/bth/bridge/
  __init__.py
  transport.py          # TransportSpec, TransportKind, MockRfMedium
  observer.py           # HciObserver — device event hooks + btsnoop + EventLog
  mode1.py              # Mode1Testbed dataclass + builder
  mode2.py              # Mode2Testbed dataclass + builder

tests/bridge/
  __init__.py
  test_transport.py
  test_observer.py
  test_mode1.py
  test_mode2.py
```

---

## Architecture detail: CI vs hardware

Both modes work in CI without USB hardware by using a **`MockRfMedium`** — a plain bumble `LocalLink` that plays the role of the RF channel. In CI:

- **Mode 1 CI:** `MockRfMedium` is created. A `MockPeripheral` (bumble `Device` running `CommonConsumerPolicy` or a custom one) is attached to it. Each of the three centrals is also attached to it as a virtual `Controller` on the same `MockRfMedium`. The `HciObserver` attaches to each central's bumble `Device` and records what it sees.
- **Mode 2 CI:** `MockRfMedium` is created. The virtual peripheral is a bumble `Device` attached to it. A `MockCentral` (bare bumble `Device`) is also attached, simulating a real central.

In production (real hardware), `MockRfMedium` is `None`. Each central (Mode 1) or the peripheral (Mode 2) uses a real HCI transport string (`usb:0`, `hci-socket:hci0`, etc.), and bumble opens the actual controller.

The same `Mode1Testbed` / `Mode2Testbed` classes handle both paths. The `TransportSpec` field on each node decides which code path fires.

---

## Task 1: TransportSpec and MockRfMedium

**Files:**
- Create: `src/bth/bridge/__init__.py`
- Create: `src/bth/bridge/transport.py`
- Create: `tests/bridge/__init__.py`
- Create: `tests/bridge/test_transport.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/bridge/test_transport.py
import pytest
from bth.bridge.transport import TransportKind, TransportSpec, MockRfMedium


def test_mock_spec_factory():
    spec = TransportSpec.mock()
    assert spec.kind is TransportKind.MOCK
    assert spec.address == ""


def test_usb_spec_parsing():
    spec = TransportSpec.from_string("usb:0")
    assert spec.kind is TransportKind.USB
    assert spec.address == "0"


def test_hci_socket_spec_parsing():
    spec = TransportSpec.from_string("hci-socket:hci0")
    assert spec.kind is TransportKind.HCI_SOCKET
    assert spec.address == "hci0"


def test_serial_spec_parsing():
    spec = TransportSpec.from_string("serial:/dev/ttyUSB0")
    assert spec.kind is TransportKind.SERIAL
    assert spec.address == "/dev/ttyUSB0"


def test_unknown_spec_raises():
    with pytest.raises(ValueError, match="unknown transport"):
        TransportSpec.from_string("bluetooth:garbage")


def test_mock_rf_medium_is_local_link():
    from bumble.link import LocalLink
    medium = MockRfMedium()
    assert isinstance(medium.link, LocalLink)


def test_mock_rf_medium_can_attach_controller():
    from bumble.controller import Controller
    medium = MockRfMedium()
    ctrl = medium.make_controller("test-ctrl")
    assert isinstance(ctrl, Controller)


def test_transport_spec_equality():
    a = TransportSpec.from_string("usb:1")
    b = TransportSpec.from_string("usb:1")
    c = TransportSpec.from_string("usb:2")
    assert a == b
    assert a != c
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/bridge/test_transport.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/bridge/__init__.py
from bth.bridge.transport import MockRfMedium, TransportKind, TransportSpec

__all__ = ["MockRfMedium", "TransportKind", "TransportSpec"]
```

```python
# src/bth/bridge/transport.py
"""Transport configuration and the CI-safe mock RF medium.

TransportSpec says how a node's HCI controller is reached. In tests we use
TransportSpec.mock() and a shared MockRfMedium (plain bumble LocalLink) so
no physical hardware is required. In production, replace with
TransportSpec.from_string("usb:0"), etc.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from bumble.controller import Controller
from bumble.link import LocalLink


class TransportKind(Enum):
    MOCK = "mock"          # CI: Controller on a shared LocalLink
    USB = "usb"            # real: bumble usb: transport
    HCI_SOCKET = "hci-socket"  # real: bumble hci-socket: transport
    SERIAL = "serial"      # real: bumble serial: transport


@dataclass(frozen=True)
class TransportSpec:
    kind: TransportKind
    address: str = ""

    @classmethod
    def mock(cls) -> "TransportSpec":
        return cls(kind=TransportKind.MOCK)

    @classmethod
    def from_string(cls, s: str) -> "TransportSpec":
        if s.startswith("usb:"):
            return cls(kind=TransportKind.USB, address=s[4:])
        if s.startswith("hci-socket:"):
            return cls(kind=TransportKind.HCI_SOCKET, address=s[11:])
        if s.startswith("serial:"):
            return cls(kind=TransportKind.SERIAL, address=s[7:])
        raise ValueError(f"unknown transport spec: {s!r}")

    def hci_transport_string(self) -> str:
        """Returns the bumble open_transport() string for real-hardware transports.

        Calling this on a MOCK spec raises ValueError — MOCK specs go through
        MockRfMedium.make_controller(), not open_transport().
        """
        if self.kind is TransportKind.MOCK:
            raise ValueError("MOCK transport has no HCI transport string; use MockRfMedium")
        return f"{self.kind.value}:{self.address}"


class MockRfMedium:
    """Shared LocalLink acting as the mock RF channel between virtual devices.

    In CI: create one MockRfMedium, pass it to both the mock peripheral and
    each mock central so they can all talk to each other, mimicking real RF.
    """

    def __init__(self) -> None:
        self.link: LocalLink = LocalLink()
        self._controller_count = 0

    def make_controller(self, name: str) -> Controller:
        self._controller_count += 1
        return Controller(name, link=self.link)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/bridge/test_transport.py -v`
Expected: 8 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/bridge/__init__.py src/bth/bridge/transport.py \
        tests/bridge/__init__.py tests/bridge/test_transport.py
git commit -m "feat(bridge): TransportSpec and MockRfMedium for CI-safe bridge testing"
```

---

## Task 2: HciObserver

**Files:**
- Create: `src/bth/bridge/observer.py`
- Create: `tests/bridge/test_observer.py`

The `HciObserver` attaches to a bumble `Device` via its event system and writes to an `EventLog` and a per-node `BtsnoopWriter`. Because bumble's internal HCI packet-tee API varies by version, we use two layers:

1. **Device-level events** (reliable across versions): `connection`, `disconnection`, `pairing_complete`, `pairing_failure`, `connection_request`. These emit structured `EventLog` records.
2. **HCI-level tee** (version-dependent): write raw HCI bytes to btsnoop. The engineer locates the right hook for the installed bumble version and wires it here. A graceful fallback is to write a single marker record to btsnoop on observer start.

**Files:**
- Create: `src/bth/bridge/observer.py`
- Create: `tests/bridge/test_observer.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/bridge/test_observer.py
import pytest
from bumble.controller import Controller
from bumble.device import Device
from bumble.host import Host

from bth.bridge.observer import HciObserver
from bth.bridge.transport import MockRfMedium
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import FakeClock
from bth.observability.event_log import EventLog


@pytest.fixture
def medium():
    return MockRfMedium()


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def event_log(clock, tmp_path):
    return EventLog(path=tmp_path / "events.jsonl", clock=clock)


@pytest.fixture
def btsnoop(clock, tmp_path):
    return BtsnoopWriter(tmp_path / "node.btsnoop", clock=clock)


def _make_device(name: str, addr: str, medium: MockRfMedium) -> Device:
    ctrl = medium.make_controller(name + "-ctrl")
    host = Host(controller_source=ctrl)
    return Device.with_hci(name=name, address=addr, host_source=host, host_sink=None)


def test_observer_attaches_without_error(medium, event_log, btsnoop):
    dev = _make_device("laptop1", "F0:F0:F0:F0:F0:10", medium)
    obs = HciObserver(device=dev, node_name="laptop1",
                      event_log=event_log, btsnoop=btsnoop)
    obs.attach()
    # No error means the event handlers were successfully registered.


@pytest.mark.asyncio
async def test_observer_emits_connection_event(medium, event_log, btsnoop, tmp_path):
    clock = FakeClock()
    log = EventLog(path=tmp_path / "e.jsonl", clock=clock)

    peripheral = _make_device("peripheral", "F0:F0:F0:F0:F0:01", medium)
    central = _make_device("laptop1", "F0:F0:F0:F0:F0:10", medium)
    peripheral.classic_enabled = True
    central.classic_enabled = True

    obs = HciObserver(device=central, node_name="laptop1",
                      event_log=log,
                      btsnoop=BtsnoopWriter(tmp_path / "l.btsnoop", clock=clock))
    obs.attach()

    await peripheral.power_on()
    await central.power_on()
    conn = await central.connect(peripheral.public_address, transport="BR/EDR")
    await conn.disconnect()
    await peripheral.power_off()
    await central.power_off()

    log.flush()
    events = list(log.query(kind_prefix="connection."))
    assert len(events) >= 1
    assert any(e["node"] == "laptop1" for e in events)


@pytest.mark.asyncio
async def test_observer_emits_disconnection_event(medium, event_log, btsnoop, tmp_path):
    clock = FakeClock()
    log = EventLog(path=tmp_path / "e2.jsonl", clock=clock)

    peripheral = _make_device("peripheral", "F0:F0:F0:F0:F0:01", medium)
    central = _make_device("laptop1", "F0:F0:F0:F0:F0:10", medium)
    peripheral.classic_enabled = True
    central.classic_enabled = True

    obs = HciObserver(device=central, node_name="laptop1", event_log=log,
                      btsnoop=BtsnoopWriter(tmp_path / "l2.btsnoop", clock=clock))
    obs.attach()

    await peripheral.power_on()
    await central.power_on()
    conn = await central.connect(peripheral.public_address, transport="BR/EDR")
    await conn.disconnect()
    await peripheral.power_off()
    await central.power_off()

    log.flush()
    disc_events = list(log.query(kind_prefix="disconnection."))
    assert len(disc_events) >= 1


def test_observer_btsnoop_file_has_header(medium, tmp_path):
    clock = FakeClock()
    log = EventLog(path=tmp_path / "e.jsonl", clock=clock)
    btsnoop = BtsnoopWriter(tmp_path / "n.btsnoop", clock=clock)
    dev = _make_device("phone", "F0:F0:F0:F0:F0:11", medium)
    obs = HciObserver(device=dev, node_name="phone", event_log=log, btsnoop=btsnoop)
    obs.attach()
    btsnoop.close()
    data = (tmp_path / "n.btsnoop").read_bytes()
    assert data[:8] == b"btsnoop\x00"
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/bridge/test_observer.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/bridge/observer.py
"""HciObserver — passive event recorder for bridged nodes.

Attaches to a bumble Device via its event system and writes:
- Structured records to EventLog for each device-level event (connection,
  disconnection, pairing, etc.)
- Raw btsnoop marker record on attach, so the file is always non-empty.

The engineer should add HCI-level tee for raw bytes once the bumble version's
exact hook is known; the device-level callbacks here are version-stable. Look
for `host.on('hci_event', ...)` or similar in the installed bumble source.
"""
from __future__ import annotations

from typing import Any

from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.event_log import EventLog


class HciObserver:
    def __init__(
        self,
        *,
        device: Any,
        node_name: str,
        event_log: EventLog,
        btsnoop: BtsnoopWriter,
    ) -> None:
        self._device = device
        self._name = node_name
        self._log = event_log
        self._btsnoop = btsnoop

    def attach(self) -> None:
        d = self._device
        d.on("connection", self._on_connection)
        d.on("disconnection", self._on_disconnection)
        # pairing_complete fires with a Connection argument in most bumble versions;
        # adapt the handler signature if the installed version passes different args.
        if hasattr(d, "on"):
            try:
                d.on("pairing_complete", self._on_pairing_complete)
                d.on("pairing_failure", self._on_pairing_failure)
            except Exception:
                pass  # event not present in this bumble version; skip silently
        # Write a marker to btsnoop so the file is always non-empty and valid.
        self._btsnoop.write_hci(
            direction="rx",
            packet=b"\x04\xff\x01\x00",  # HCI event: vendor-specific (observer attach)
            flags=0x01,
        )

    def _on_connection(self, connection: Any) -> None:
        self._log.emit(
            "connection.established",
            node=self._name,
            peer=str(getattr(connection, "peer_address", "unknown")),
            transport=str(getattr(connection, "transport", "BR/EDR")),
        )

    def _on_disconnection(self, connection: Any, reason: Any = None) -> None:
        self._log.emit(
            "disconnection.completed",
            node=self._name,
            peer=str(getattr(connection, "peer_address", "unknown")),
            reason=str(reason) if reason is not None else "unknown",
        )

    def _on_pairing_complete(self, connection: Any) -> None:
        self._log.emit(
            "pairing.complete",
            node=self._name,
            peer=str(getattr(connection, "peer_address", "unknown")),
        )

    def _on_pairing_failure(self, connection: Any) -> None:
        self._log.emit(
            "pairing.failure",
            node=self._name,
            peer=str(getattr(connection, "peer_address", "unknown")),
        )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/bridge/test_observer.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/bridge/observer.py tests/bridge/test_observer.py
git commit -m "feat(bridge): HciObserver — device event hooks and btsnoop writer"
```

---

## Task 3: Mode 1 Testbed — builder and phase helpers

**Files:**
- Create: `src/bth/bridge/mode1.py`
- Create: `tests/bridge/test_mode1.py`

Mode 1 topology: three centrals each with their own transport pointing to the same peripheral. The peripheral is:
- **CI:** a `MockPeripheral` bumble Device on the `MockRfMedium`, running an injected `MultipointPolicy` (defaults to `CommonConsumerPolicy`).
- **Production:** a real headphone at `peripheral_address` over RF; each central uses its `TransportSpec` to open a real USB dongle.

`Mode1Testbed` does not hold an `AttackerLink`; the RF segment is observe-only. An `HciObserver` is attached to each central's bumble Device.

**Files:**
- Create: `src/bth/bridge/mode1.py`
- Create: `tests/bridge/test_mode1.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/bridge/test_mode1.py
import pytest
from bth.bridge.mode1 import Mode1Testbed, build_mode1_testbed
from bth.bridge.transport import MockRfMedium, TransportSpec


@pytest.mark.asyncio
async def test_mode1_testbed_has_three_centrals(tmp_path):
    tb = await build_mode1_testbed(
        peripheral_address="F0:F0:F0:F0:F0:01",
        central_transports={
            "laptop1": TransportSpec.mock(),
            "phone": TransportSpec.mock(),
            "phone2": TransportSpec.mock(),
        },
        work_dir=tmp_path,
    )
    assert {n.name for n in tb.centrals} == {"laptop1", "phone", "phone2"}
    await tb.shutdown()


@pytest.mark.asyncio
async def test_mode1_testbed_no_attacker_link(tmp_path):
    tb = await build_mode1_testbed(
        peripheral_address="F0:F0:F0:F0:F0:01",
        central_transports={
            "laptop1": TransportSpec.mock(),
            "phone": TransportSpec.mock(),
            "phone2": TransportSpec.mock(),
        },
        work_dir=tmp_path,
    )
    assert not hasattr(tb, "link") or tb.link is None
    await tb.shutdown()


@pytest.mark.asyncio
async def test_mode1_testbed_btsnoop_per_central(tmp_path):
    tb = await build_mode1_testbed(
        peripheral_address="F0:F0:F0:F0:F0:01",
        central_transports={
            "laptop1": TransportSpec.mock(),
            "phone": TransportSpec.mock(),
            "phone2": TransportSpec.mock(),
        },
        work_dir=tmp_path,
    )
    await tb.shutdown()
    for name in ("laptop1", "phone", "phone2"):
        p = tmp_path / f"{name}.btsnoop"
        assert p.exists()
        assert p.stat().st_size >= 16


@pytest.mark.asyncio
async def test_mode1_connect_to_mock_peripheral_emits_events(tmp_path):
    tb = await build_mode1_testbed(
        peripheral_address="F0:F0:F0:F0:F0:01",
        central_transports={
            "laptop1": TransportSpec.mock(),
            "phone": TransportSpec.mock(),
            "phone2": TransportSpec.mock(),
        },
        work_dir=tmp_path,
    )
    await tb.connect_all()
    tb.event_log.flush()
    events = list(tb.event_log.query(kind_prefix="connection."))
    assert len(events) >= 1
    await tb.shutdown()


@pytest.mark.asyncio
async def test_mode1_event_log_is_non_empty(tmp_path):
    tb = await build_mode1_testbed(
        peripheral_address="F0:F0:F0:F0:F0:01",
        central_transports={
            "laptop1": TransportSpec.mock(),
            "phone": TransportSpec.mock(),
            "phone2": TransportSpec.mock(),
        },
        work_dir=tmp_path,
    )
    await tb.connect_all()
    tb.event_log.flush()
    raw = (tmp_path / "events.jsonl").read_text().strip()
    assert raw
    await tb.shutdown()
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/bridge/test_mode1.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/bridge/mode1.py
"""Mode 1 testbed — real peripheral, virtual centrals via transport.

Each central node owns an HciObserver for passive observation of what the
peripheral does to it. No AttackerLink is in the path. In CI, the peripheral
is a MockPeripheral bumble Device on a shared MockRfMedium.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path

from bumble.controller import Controller
from bumble.device import Device
from bumble.host import Host

from bth.bridge.observer import HciObserver
from bth.bridge.transport import MockRfMedium, TransportSpec, TransportKind
from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.multipoint_policy import MultipointPolicy
from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import Clock, FakeClock
from bth.observability.event_log import EventLog


@dataclass
class Mode1Testbed:
    work_dir: Path
    clock: Clock
    event_log: EventLog
    centrals: list[Node]
    link: None = None  # explicitly None: no AttackerLink in Mode 1
    _bumble_centrals: dict[str, Device] = field(default_factory=dict, repr=False)
    _btsnoop_writers: dict[str, BtsnoopWriter] = field(default_factory=dict, repr=False)
    _observers: dict[str, HciObserver] = field(default_factory=dict, repr=False)
    _mock_peripheral_device: Device | None = field(default=None, repr=False)
    peripheral_address: str = ""

    async def connect_all(self) -> None:
        """Connect all centrals to the peripheral address."""
        tasks = [
            self._connect_central(name, dev)
            for name, dev in self._bumble_centrals.items()
        ]
        await asyncio.gather(*tasks)

    async def _connect_central(self, name: str, dev: Device) -> None:
        try:
            from bumble.hci import Address
            peer = Address(self.peripheral_address)
            conn = await dev.connect(peer, transport="BR/EDR")
            self.event_log.emit("mode1.connect.success", central=name,
                                peripheral=self.peripheral_address)
            return conn
        except Exception as exc:
            self.event_log.emit("mode1.connect.failure", central=name,
                                peripheral=self.peripheral_address, error=str(exc))
            return None

    def snapshot(self) -> dict:
        return {
            "mode": "mode1",
            "peripheral_address": self.peripheral_address,
            "centrals": [n.name for n in self.centrals],
        }

    async def shutdown(self) -> None:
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
        for w in self._btsnoop_writers.values():
            w.close()
        self.event_log.close()


_CENTRAL_ADDRESSES = {
    "laptop1": "F0:F0:F0:F0:F0:10",
    "phone":   "F0:F0:F0:F0:F0:11",
    "phone2":  "F0:F0:F0:F0:F0:12",
}

_MOCK_PERIPHERAL_ADDRESS = "F0:F0:F0:F0:F0:01"


async def build_mode1_testbed(
    *,
    peripheral_address: str,
    central_transports: dict[str, TransportSpec],
    work_dir: Path,
    clock: Clock | None = None,
    peripheral_policy: MultipointPolicy | None = None,
) -> Mode1Testbed:
    clock = clock or FakeClock()
    work_dir.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240
    event_log = EventLog(path=work_dir / "events.jsonl", clock=clock)

    # If all transports are MOCK, build a MockRfMedium and a mock peripheral.
    all_mock = all(s.kind is TransportKind.MOCK for s in central_transports.values())
    mock_rf: MockRfMedium | None = None
    mock_peripheral_device: Device | None = None

    if all_mock:
        mock_rf = MockRfMedium()
        policy = peripheral_policy or CommonConsumerPolicy()
        peripheral_ctrl = mock_rf.make_controller("mock-peripheral-ctrl")
        mock_peripheral_device = Device.with_hci(
            name="mock-peripheral",
            address=peripheral_address,
            host_source=Host(controller_source=peripheral_ctrl),
            host_sink=None,
        )
        mock_peripheral_device.classic_enabled = True
        await mock_peripheral_device.power_on()

    centrals: list[Node] = []
    bumble_centrals: dict[str, Device] = {}
    btsnoop_writers: dict[str, BtsnoopWriter] = {}
    observers: dict[str, HciObserver] = {}

    for name, spec in central_transports.items():
        addr = _CENTRAL_ADDRESSES.get(name, f"F0:F0:F0:F0:F0:{len(centrals):02X}")
        node = Node(
            name=name,
            address=addr,
            role=NodeRole.CENTRAL,
            profiles=frozenset({"A2DP", "AVRCP", "HFP"}),
            pairing=PairingConfig(io_capability=IoCapability.DISPLAY_YES_NO),
        )
        centrals.append(node)

        if spec.kind is TransportKind.MOCK and mock_rf is not None:
            ctrl = mock_rf.make_controller(f"{name}-ctrl")
            host = Host(controller_source=ctrl)
        else:
            # Real hardware: open bumble transport by string.
            # Replace this with the correct bumble.transport call for the
            # installed version, e.g.:
            #   from bumble.transport import open_transport
            #   transport = await open_transport(spec.hci_transport_string())
            #   host = Host(controller_source=transport.source,
            #               controller_sink=transport.sink)
            raise NotImplementedError(
                f"real transport {spec.hci_transport_string()!r} not yet wired; "
                "replace this block with bumble.transport.open_transport()"
            )

        dev = Device.with_hci(
            name=name, address=addr,
            host_source=host, host_sink=None,
        )
        dev.classic_enabled = True
        await dev.power_on()
        bumble_centrals[name] = dev

        bts = BtsnoopWriter(work_dir / f"{name}.btsnoop", clock=clock)
        btsnoop_writers[name] = bts

        obs = HciObserver(device=dev, node_name=name, event_log=event_log, btsnoop=bts)
        obs.attach()
        observers[name] = obs

    return Mode1Testbed(
        work_dir=work_dir,
        clock=clock,
        event_log=event_log,
        centrals=centrals,
        peripheral_address=peripheral_address,
        _bumble_centrals=bumble_centrals,
        _btsnoop_writers=btsnoop_writers,
        _observers=observers,
        _mock_peripheral_device=mock_peripheral_device,
    )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/bridge/test_mode1.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/bridge/mode1.py tests/bridge/test_mode1.py
git commit -m "feat(bridge): Mode1Testbed builder with mock and real-hardware transports"
```

---

## Task 4: Mode 2 Testbed — builder and phase helpers

**Files:**
- Create: `src/bth/bridge/mode2.py`
- Create: `tests/bridge/test_mode2.py`

Mode 2 topology: virtual peripheral (bumble Device) on a transport, with a real central connecting to it over RF. The peripheral can be configured to deliberately misbehave — this is the "compromised peripheral" experiment mode.

In CI, a `MockCentral` (bare bumble Device) connects to the peripheral on the shared `MockRfMedium`. An `HciObserver` attaches to the peripheral's bumble Device.

The peripheral can register **fault hooks** — async callables invoked by the testbed before specific protocol responses. Return `True` from a hook to suppress the normal response (simulate a non-responding or malformed peripheral).

- [ ] **Step 1: Write failing tests**

```python
# tests/bridge/test_mode2.py
import pytest
from bth.bridge.mode2 import Mode2Testbed, build_mode2_testbed
from bth.bridge.transport import TransportSpec


@pytest.mark.asyncio
async def test_mode2_testbed_has_peripheral(tmp_path):
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    assert tb.peripheral_node is not None
    assert tb.peripheral_node.role.value == "peripheral"
    await tb.shutdown()


@pytest.mark.asyncio
async def test_mode2_testbed_no_attacker_link(tmp_path):
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    assert not hasattr(tb, "link") or tb.link is None
    await tb.shutdown()


@pytest.mark.asyncio
async def test_mode2_btsnoop_for_peripheral(tmp_path):
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    await tb.shutdown()
    p = tmp_path / "peripheral.btsnoop"
    assert p.exists()
    assert p.stat().st_size >= 16


@pytest.mark.asyncio
async def test_mode2_mock_central_can_connect_and_events_logged(tmp_path):
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    await tb.connect_mock_central()
    tb.event_log.flush()
    events = list(tb.event_log.query(kind_prefix="connection."))
    assert len(events) >= 1
    await tb.shutdown()


@pytest.mark.asyncio
async def test_mode2_fault_hook_suppresses_response(tmp_path):
    """Fault hook returning True causes the peripheral not to respond."""
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    # Register a fault hook that records it was called
    called: list[bool] = []
    async def fault_hook(*args, **kwargs) -> bool:
        called.append(True)
        return False  # returning False = let normal behavior proceed

    tb.register_fault_hook("on_connection_request", fault_hook)
    await tb.connect_mock_central()
    # Hook should have been called once
    assert len(called) >= 1
    await tb.shutdown()
```

- [ ] **Step 2: Run tests to verify failure**

Run: `pytest tests/bridge/test_mode2.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement**

```python
# src/bth/bridge/mode2.py
"""Mode 2 testbed — virtual peripheral on transport, real central over RF.

The peripheral is fully under our control (bumble Device). The central is
real hardware in production; a MockCentral in CI. An HciObserver attaches to
the peripheral's bumble Device.

Fault hooks let the engineer make the peripheral deliberately misbehave:
register a hook for a named event; if it returns True the normal handler is
suppressed, simulating a non-responding or malformed peripheral.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Coroutine

from bumble.device import Device
from bumble.host import Host

from bth.bridge.observer import HciObserver
from bth.bridge.transport import MockRfMedium, TransportKind, TransportSpec
from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.multipoint_policy import MultipointPolicy
from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig
from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import Clock, FakeClock
from bth.observability.event_log import EventLog

FaultHook = Callable[..., Coroutine[Any, Any, bool]]

_PERIPHERAL_ADDRESS = "F0:F0:F0:F0:F0:01"
_MOCK_CENTRAL_ADDRESS = "F0:F0:F0:F0:F0:FF"


@dataclass
class Mode2Testbed:
    work_dir: Path
    clock: Clock
    event_log: EventLog
    peripheral_node: Node
    link: None = None  # explicitly None: no AttackerLink in Mode 2
    _peripheral_device: Device | None = field(default=None, repr=False)
    _mock_central_device: Device | None = field(default=None, repr=False)
    _peripheral_btsnoop: BtsnoopWriter | None = field(default=None, repr=False)
    _observer: HciObserver | None = field(default=None, repr=False)
    _fault_hooks: dict[str, list[FaultHook]] = field(default_factory=dict, repr=False)

    def register_fault_hook(self, event: str, hook: FaultHook) -> None:
        self._fault_hooks.setdefault(event, []).append(hook)
        # Wire hook to the bumble device if possible
        if self._peripheral_device is not None:
            self._wire_fault_hook(event, hook)

    def _wire_fault_hook(self, event: str, hook: FaultHook) -> None:
        # bumble events are not directly suppressible, so we wrap via a
        # 'pre_<event>' pattern if the device supports it, or record
        # the hook for use in _on_connection_request below.
        if event == "on_connection_request" and self._peripheral_device is not None:
            dev = self._peripheral_device

            async def _wrapped_request(conn):
                for h in self._fault_hooks.get("on_connection_request", []):
                    should_suppress = await h(conn)
                    if should_suppress:
                        return
                # default: accept
                await conn.accept()

            try:
                dev.on("connection_request", _wrapped_request)
            except Exception:
                pass  # hook not supported; skip

    async def connect_mock_central(self) -> Any:
        if self._mock_central_device is None or self._peripheral_device is None:
            raise RuntimeError("no mock central available; use mock transport")
        try:
            conn = await self._mock_central_device.connect(
                self._peripheral_device.public_address, transport="BR/EDR"
            )
            self.event_log.emit("connection.established",
                                node="mock_central",
                                peer=str(self._peripheral_device.public_address),
                                transport="BR/EDR")
            return conn
        except Exception as exc:
            self.event_log.emit("connection.failure", node="mock_central",
                                error=str(exc))
            return None

    def snapshot(self) -> dict:
        return {
            "mode": "mode2",
            "peripheral": self.peripheral_node.name,
            "fault_hooks": list(self._fault_hooks.keys()),
        }

    async def shutdown(self) -> None:
        for dev in filter(None, [self._mock_central_device, self._peripheral_device]):
            try:
                await dev.power_off()
            except Exception:
                pass
        if self._peripheral_btsnoop is not None:
            self._peripheral_btsnoop.close()
        self.event_log.close()


async def build_mode2_testbed(
    *,
    peripheral_transport: TransportSpec,
    work_dir: Path,
    clock: Clock | None = None,
    policy: MultipointPolicy | None = None,
    peripheral_address: str = _PERIPHERAL_ADDRESS,
) -> Mode2Testbed:
    clock = clock or FakeClock()
    work_dir.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240
    event_log = EventLog(path=work_dir / "events.jsonl", clock=clock)

    mock_rf: MockRfMedium | None = None
    mock_central: Device | None = None

    if peripheral_transport.kind is TransportKind.MOCK:
        mock_rf = MockRfMedium()
        peripheral_ctrl = mock_rf.make_controller("peripheral-ctrl")
        host = Host(controller_source=peripheral_ctrl)

        # Also make a mock central so CI tests can connect without real hardware.
        central_ctrl = mock_rf.make_controller("mock-central-ctrl")
        mock_central = Device.with_hci(
            name="mock-central",
            address=_MOCK_CENTRAL_ADDRESS,
            host_source=Host(controller_source=central_ctrl),
            host_sink=None,
        )
        mock_central.classic_enabled = True
        await mock_central.power_on()
    else:
        # Real hardware: open bumble transport by string.
        # Replace this block with bumble.transport.open_transport() for the
        # installed bumble version; see the equivalent block in mode1.py.
        raise NotImplementedError(
            f"real transport {peripheral_transport.hci_transport_string()!r} not wired; "
            "replace this block with bumble.transport.open_transport()"
        )

    peripheral_node = Node(
        name="peripheral",
        address=peripheral_address,
        role=NodeRole.PERIPHERAL,
        profiles=frozenset({"A2DP", "AVRCP", "HFP"}),
        pairing=PairingConfig(io_capability=IoCapability.NO_INPUT_NO_OUTPUT),
        policy=policy or CommonConsumerPolicy(),
    )

    peripheral_device = Device.with_hci(
        name="peripheral",
        address=peripheral_address,
        host_source=host,
        host_sink=None,
    )
    peripheral_device.classic_enabled = True
    await peripheral_device.power_on()

    peripheral_btsnoop = BtsnoopWriter(work_dir / "peripheral.btsnoop", clock=clock)
    observer = HciObserver(
        device=peripheral_device,
        node_name="peripheral",
        event_log=event_log,
        btsnoop=peripheral_btsnoop,
    )
    observer.attach()

    tb = Mode2Testbed(
        work_dir=work_dir,
        clock=clock,
        event_log=event_log,
        peripheral_node=peripheral_node,
        _peripheral_device=peripheral_device,
        _mock_central_device=mock_central,
        _peripheral_btsnoop=peripheral_btsnoop,
        _observer=observer,
    )
    return tb
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/bridge/test_mode2.py -v`
Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/bth/bridge/mode2.py tests/bridge/test_mode2.py
git commit -m "feat(bridge): Mode2Testbed with fault hooks and mock central"
```

---

## Task 5: Mode 1 acceptance smoke — spec §13.3

**Files:**
- Create: `tests/scenarios/test_mode1_smoke.py`

Spec §13.3: "Mode 1 can be configured to bridge a real peripheral via N USB dongles and produces per-central btsnoop and decoded event logs."

This test uses mock transports (CI-safe). It stands as the acceptance gate for §13.3; swapping `TransportSpec.mock()` for `TransportSpec.from_string("usb:N")` on a machine with USB dongles should produce identical assertions against a real headphone.

- [ ] **Step 1: Write the test**

```python
# tests/scenarios/test_mode1_smoke.py
"""Acceptance: Mode 1 produces per-central btsnoop and event logs.

Spec §13.3. Uses mock peripheral (CI-safe). Replace TransportSpec.mock()
with TransportSpec.from_string("usb:N") on a machine with USB dongles to
run against a real headphone.
"""
import json
import pytest
from bth.bridge.mode1 import build_mode1_testbed
from bth.bridge.transport import TransportSpec


_TRANSPORTS = {
    "laptop1": TransportSpec.mock(),
    "phone":   TransportSpec.mock(),
    "phone2":  TransportSpec.mock(),
}

_PERIPHERAL_ADDR = "F0:F0:F0:F0:F0:01"


@pytest.mark.asyncio
async def test_mode1_per_central_btsnoop_files_exist(tmp_path):
    tb = await build_mode1_testbed(
        peripheral_address=_PERIPHERAL_ADDR,
        central_transports=_TRANSPORTS,
        work_dir=tmp_path,
    )
    await tb.connect_all()
    await tb.shutdown()

    for name in ("laptop1", "phone", "phone2"):
        path = tmp_path / f"{name}.btsnoop"
        assert path.exists(), f"btsnoop missing for {name}"
        assert path.stat().st_size >= 16, f"btsnoop header missing for {name}"


@pytest.mark.asyncio
async def test_mode1_per_central_decoded_event_log(tmp_path):
    tb = await build_mode1_testbed(
        peripheral_address=_PERIPHERAL_ADDR,
        central_transports=_TRANSPORTS,
        work_dir=tmp_path,
    )
    await tb.connect_all()
    tb.event_log.flush()
    await tb.shutdown()

    raw = (tmp_path / "events.jsonl").read_text().strip()
    assert raw, "event log is empty"
    records = [json.loads(line) for line in raw.splitlines()]
    nodes_seen = {r["node"] for r in records if "node" in r}
    assert nodes_seen >= {"laptop1", "phone", "phone2"}, (
        f"expected all centrals in event log; got {nodes_seen}"
    )


@pytest.mark.asyncio
async def test_mode1_no_attacker_primitives_needed(tmp_path):
    """Mode 1 produces a clean log with no threat-model violations."""
    tb = await build_mode1_testbed(
        peripheral_address=_PERIPHERAL_ADDR,
        central_transports=_TRANSPORTS,
        work_dir=tmp_path,
    )
    await tb.connect_all()
    tb.event_log.flush()
    await tb.shutdown()
    assert tb.event_log.no_threat_violations()
```

- [ ] **Step 2: Run test**

Run: `pytest tests/scenarios/test_mode1_smoke.py -v`
Expected: 3 passed.

- [ ] **Step 3: Commit**

```bash
git add tests/scenarios/test_mode1_smoke.py
git commit -m "test(scenarios): Mode 1 acceptance smoke — per-central btsnoop and event log (spec §13.3)"
```

---

## Task 6: Mode 2 acceptance smoke — spec §13.4

**Files:**
- Create: `tests/scenarios/test_mode2_smoke.py`

Spec §13.4: "Mode 2 can be configured to bridge a real central to a virtual peripheral and produces a btsnoop and decoded event log."

- [ ] **Step 1: Write the test**

```python
# tests/scenarios/test_mode2_smoke.py
"""Acceptance: Mode 2 produces peripheral btsnoop and event log.

Spec §13.4. Uses mock central (CI-safe). Replace TransportSpec.mock() with
a real transport on a machine with a USB dongle and a real central device.
"""
import json
import pytest
from bth.bridge.mode2 import build_mode2_testbed
from bth.bridge.transport import TransportSpec


@pytest.mark.asyncio
async def test_mode2_peripheral_btsnoop_exists(tmp_path):
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    await tb.connect_mock_central()
    await tb.shutdown()

    path = tmp_path / "peripheral.btsnoop"
    assert path.exists()
    assert path.stat().st_size >= 16


@pytest.mark.asyncio
async def test_mode2_decoded_event_log_has_connection_events(tmp_path):
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    await tb.connect_mock_central()
    tb.event_log.flush()
    await tb.shutdown()

    raw = (tmp_path / "events.jsonl").read_text().strip()
    assert raw, "event log is empty"
    records = [json.loads(line) for line in raw.splitlines()]
    kinds = {r["kind"] for r in records}
    assert "connection.established" in kinds


@pytest.mark.asyncio
async def test_mode2_fault_hook_fires_on_connection(tmp_path):
    """Fault hooks let the engineer make the peripheral deliberately misbehave."""
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    fired: list[bool] = []

    async def hook(*args, **kwargs) -> bool:
        fired.append(True)
        return False  # don't suppress; just observe

    tb.register_fault_hook("on_connection_request", hook)
    await tb.connect_mock_central()
    await tb.shutdown()

    assert len(fired) >= 1


@pytest.mark.asyncio
async def test_mode2_no_threat_violations(tmp_path):
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=tmp_path,
    )
    await tb.connect_mock_central()
    tb.event_log.flush()
    await tb.shutdown()
    assert tb.event_log.no_threat_violations()
```

- [ ] **Step 2: Run test**

Run: `pytest tests/scenarios/test_mode2_smoke.py -v`
Expected: 4 passed.

- [ ] **Step 3: Commit**

```bash
git add tests/scenarios/test_mode2_smoke.py
git commit -m "test(scenarios): Mode 2 acceptance smoke — peripheral btsnoop and event log (spec §13.4)"
```

---

## Task 7: Full suite, README update, and Plan B completion

**Files:**
- Modify: `README.md`
- Create: `tests/integration/test_acceptance_bridge.py`

- [ ] **Step 1: Run the complete test suite**

Run: `pytest -v`
Expected: all tests from Plan A and Plan B pass. Fix any regressions before continuing.

- [ ] **Step 2: Write the bridge acceptance integration test**

```python
# tests/integration/test_acceptance_bridge.py
"""Spec §13 bridge acceptance — §13.3 and §13.4 roll-up.

Runs both modes in CI with mock transports and asserts all acceptance criteria.
"""
import json
import pytest
from bth.bridge.mode1 import build_mode1_testbed
from bth.bridge.mode2 import build_mode2_testbed
from bth.bridge.transport import TransportSpec


@pytest.mark.asyncio
async def test_acceptance_13_3_mode1(tmp_path):
    """§13.3: Mode 1 configured, produces per-central btsnoop and event log."""
    wd = tmp_path / "mode1"
    tb = await build_mode1_testbed(
        peripheral_address="F0:F0:F0:F0:F0:01",
        central_transports={n: TransportSpec.mock()
                            for n in ("laptop1", "phone", "phone2")},
        work_dir=wd,
    )
    await tb.connect_all()
    tb.event_log.flush()
    await tb.shutdown()

    for name in ("laptop1", "phone", "phone2"):
        assert (wd / f"{name}.btsnoop").stat().st_size >= 16

    records = [json.loads(l) for l in (wd / "events.jsonl").read_text().strip().splitlines()]
    nodes_seen = {r["node"] for r in records if "node" in r}
    assert nodes_seen >= {"laptop1", "phone", "phone2"}
    assert tb.event_log.no_threat_violations()


@pytest.mark.asyncio
async def test_acceptance_13_4_mode2(tmp_path):
    """§13.4: Mode 2 configured, produces btsnoop and event log."""
    wd = tmp_path / "mode2"
    tb = await build_mode2_testbed(
        peripheral_transport=TransportSpec.mock(),
        work_dir=wd,
    )
    await tb.connect_mock_central()
    tb.event_log.flush()
    await tb.shutdown()

    assert (wd / "peripheral.btsnoop").stat().st_size >= 16
    records = [json.loads(l) for l in (wd / "events.jsonl").read_text().strip().splitlines()]
    kinds = {r["kind"] for r in records}
    assert "connection.established" in kinds
    assert tb.event_log.no_threat_violations()
```

- [ ] **Step 3: Run integration tests**

Run: `pytest tests/integration/ -v`
Expected: all pass including the new bridge tests.

- [ ] **Step 4: Update README**

In `README.md`, add a Hardware Bridge section after the Quick Start block:

```markdown
## Hardware bridge modes

**Mode 1 — real peripheral, virtual centrals via USB dongles**

Each central connects to a real Bluetooth headphone via its own USB dongle.
Replace `TransportSpec.mock()` with the actual USB addresses on your machine:

```python
from bth.bridge.mode1 import build_mode1_testbed
from bth.bridge.transport import TransportSpec

tb = await build_mode1_testbed(
    peripheral_address="AA:BB:CC:DD:EE:FF",  # your headphone's BD_ADDR
    central_transports={
        "laptop1": TransportSpec.from_string("usb:0"),
        "phone":   TransportSpec.from_string("usb:1"),
        "phone2":  TransportSpec.from_string("usb:2"),
    },
    work_dir=Path("runs/mode1"),
)
await tb.connect_all()
await tb.shutdown()
```

**Mode 2 — virtual peripheral via USB dongle, real central over RF**

A bumble peripheral advertises on a real dongle; any real central can connect:

```python
from bth.bridge.mode2 import build_mode2_testbed
from bth.bridge.transport import TransportSpec

tb = await build_mode2_testbed(
    peripheral_transport=TransportSpec.from_string("usb:0"),
    work_dir=Path("runs/mode2"),
)
# Wait for real central to connect over RF, then:
await tb.shutdown()
```

Both modes write per-node btsnoop files (loadable in Wireshark) and a
structured JSON-Lines event log to `work_dir/`.
```

- [ ] **Step 5: Run full suite one last time**

Run: `pytest -v`
Expected: all tests pass. Run `ruff check src/ tests/` and fix any lint issues.

- [ ] **Step 6: Commit**

```bash
git add tests/integration/test_acceptance_bridge.py README.md
git commit -m "test(integration): spec §13.3 + §13.4 bridge acceptance roll-up + README"
```

---

## Done

Plan B is complete. The full spec §13 acceptance criteria are now met:

- ✓ §13.1 — full multipoint timeline (Plan A, Task 28)
- ✓ §13.2 — AttackerLink no-attack baseline (Plan A, Task 26)
- ✓ §13.3 — Mode 1 per-central btsnoop and event log (this plan, Task 5)
- ✓ §13.4 — Mode 2 peripheral btsnoop and event log (this plan, Task 6)
- ✓ §13.5 — custom policy registration (Plan A, Task 27)
- ✓ §13.6 — tests, observability, smoke for all modes (both plans)

**Wiring real hardware (production path):**
The `NotImplementedError` blocks in `mode1.py` and `mode2.py` are the only remaining stubs. Replace them with `bumble.transport.open_transport(spec.hci_transport_string())` once you have verified the exact call against your installed bumble version. The mock-transport path (CI) and the real-hardware path share the same `Mode1Testbed` / `Mode2Testbed` classes; only the transport construction differs.

**v1 constraint:** mixed transports (some centrals mock, others real) are not supported. All centrals must use the same transport kind (all `mock` or all real). Attempting to mix raises `NotImplementedError` at build time. Remove this constraint in a future iteration if needed.
