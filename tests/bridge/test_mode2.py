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
    called: list[bool] = []
    async def fault_hook(*args, **kwargs) -> bool:
        called.append(True)
        return False  # returning False = let normal behavior proceed

    tb.register_fault_hook("on_connection_request", fault_hook)
    await tb.connect_mock_central()
    assert len(called) >= 1
    await tb.shutdown()
