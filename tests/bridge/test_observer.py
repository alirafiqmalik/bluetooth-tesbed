import pytest
from bumble.controller import Controller
from bumble.device import Device
from bumble.host import Host
from bumble.core import PhysicalTransport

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
    ctrl = medium.make_controller(name + "-ctrl", address=addr)
    host = Host(controller_source=ctrl, controller_sink=ctrl)
    dev = Device(name=name, host=host)
    return dev


@pytest.mark.asyncio
async def test_observer_attaches_without_error(medium, event_log, btsnoop):
    dev = _make_device("laptop1", "F0:F0:F0:F0:F0:10", medium)
    obs = HciObserver(device=dev, node_name="laptop1",
                      event_log=event_log, btsnoop=btsnoop)
    obs.attach()


@pytest.mark.asyncio
async def test_observer_emits_connection_event(medium, tmp_path):
    clock = FakeClock()
    log = EventLog(path=tmp_path / "e.jsonl", clock=clock)

    peripheral = _make_device("peripheral", "F0:F0:F0:F0:F0:01", medium)
    central = _make_device("laptop1", "F0:F0:F0:F0:F0:10", medium)
    peripheral.classic_enabled = True
    peripheral.le_enabled = False
    central.classic_enabled = True
    central.le_enabled = False

    obs = HciObserver(device=central, node_name="laptop1",
                      event_log=log,
                      btsnoop=BtsnoopWriter(tmp_path / "l.btsnoop", clock=clock))
    obs.attach()

    await peripheral.power_on()
    await central.power_on()
    conn = await central.connect(peripheral.public_address, transport=PhysicalTransport.BR_EDR)
    await conn.disconnect()
    await peripheral.power_off()
    await central.power_off()

    log.flush()
    events = list(log.query(kind_prefix="connection."))
    assert len(events) >= 1
    assert any(e["node"] == "laptop1" for e in events)


@pytest.mark.asyncio
async def test_observer_emits_disconnection_event(medium, tmp_path):
    clock = FakeClock()
    log = EventLog(path=tmp_path / "e2.jsonl", clock=clock)

    peripheral = _make_device("peripheral", "F0:F0:F0:F0:F0:01", medium)
    central = _make_device("laptop1", "F0:F0:F0:F0:F0:10", medium)
    peripheral.classic_enabled = True
    peripheral.le_enabled = False
    central.classic_enabled = True
    central.le_enabled = False

    obs = HciObserver(device=central, node_name="laptop1", event_log=log,
                      btsnoop=BtsnoopWriter(tmp_path / "l2.btsnoop", clock=clock))
    obs.attach()

    await peripheral.power_on()
    await central.power_on()
    conn = await central.connect(peripheral.public_address, transport=PhysicalTransport.BR_EDR)
    await conn.disconnect()
    await peripheral.power_off()
    await central.power_off()

    log.flush()
    disc_events = list(log.query(kind_prefix="disconnection."))
    assert len(disc_events) >= 1


@pytest.mark.asyncio
async def test_observer_btsnoop_file_has_header(medium, tmp_path):
    clock = FakeClock()
    log = EventLog(path=tmp_path / "e.jsonl", clock=clock)
    btsnoop = BtsnoopWriter(tmp_path / "n.btsnoop", clock=clock)
    dev = _make_device("phone", "F0:F0:F0:F0:F0:11", medium)
    obs = HciObserver(device=dev, node_name="phone", event_log=log, btsnoop=btsnoop)
    obs.attach()
    btsnoop.close()
    data = (tmp_path / "n.btsnoop").read_bytes()
    assert data[:8] == b"btsnoop\x00"
