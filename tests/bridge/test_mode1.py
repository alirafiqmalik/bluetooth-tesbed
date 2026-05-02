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
