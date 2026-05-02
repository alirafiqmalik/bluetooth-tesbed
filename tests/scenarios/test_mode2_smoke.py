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
        return False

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
