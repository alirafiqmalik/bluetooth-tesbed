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

    records = [json.loads(line) for line in (wd / "events.jsonl").read_text().strip().splitlines()]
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
    records = [json.loads(line) for line in (wd / "events.jsonl").read_text().strip().splitlines()]
    kinds = {r["kind"] for r in records}
    assert "connection.established" in kinds
    assert tb.event_log.no_threat_violations()
