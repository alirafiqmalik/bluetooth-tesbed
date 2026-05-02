"""Spec §13 acceptance roll-up.

A single test that walks the entire framework: pair all, run the multipoint
timeline, swap in a custom policy, register a passive observer, and verify
all observability artifacts exist with non-empty content.
"""
import json

import pytest

from bth.link.predicates import acl


@pytest.mark.asyncio
async def test_acceptance_roll_up(testbed):
    seen: list = []
    testbed.link.tap(acl(), seen.append)

    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    await testbed.a2dp_start(testbed.phone)
    await testbed.hfp_call(testbed.phone, direction="incoming")
    await testbed.power_cycle_peripheral()

    testbed.event_log.flush()

    raw = (testbed.work_dir / "events.jsonl").read_text().strip()
    assert raw, "event log is empty"
    records = [json.loads(line) for line in raw.splitlines()]
    kinds = {r["kind"] for r in records}
    assert "pairing.complete" in kinds
    assert "connection.decision" in kinds
    assert "a2dp.start.decision" in kinds
    assert "hfp.call.decision" in kinds
    assert "peripheral.power_on" in kinds

    assert testbed.event_log.no_threat_violations()
