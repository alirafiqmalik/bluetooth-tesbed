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
