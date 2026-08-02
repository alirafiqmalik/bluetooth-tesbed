"""Acceptance: full default multipoint timeline runs end-to-end.

Spec §13.1 — pair, connect, A2DP source switch, HFP preempt, power-cycle reconnect.
"""
import pytest

from bth.nodes.multipoint_policy import (
    Accept,
    Allow,
    DisconnectAndAccept,
    PreemptA2dp,
    Suspend,
)


@pytest.mark.asyncio
async def test_full_multipoint_timeline(testbed):
    # Phase 1: pair all three centrals
    await testbed.pair_all()

    # Phase 2: connect laptop1 + phone (both fit in 2 slots)
    [d1, d2] = await testbed.connect(testbed.laptop1, testbed.phone)
    assert d1 == Accept()
    assert d2 == Accept()

    # Phase 3: laptop1 starts A2DP — first source, allowed
    assert await testbed.a2dp_start(testbed.laptop1) == Allow()

    # Phase 4: phone starts A2DP — must suspend laptop1
    assert await testbed.a2dp_start(testbed.phone) == Suspend(other="laptop1")

    # Phase 5: laptop1 reclaims A2DP (suspends phone), then phone HFP preempts
    assert await testbed.a2dp_start(testbed.laptop1) == Suspend(other="phone")
    hfp_decision = await testbed.hfp_call(testbed.phone, direction="incoming")
    assert hfp_decision == PreemptA2dp(other="laptop1")

    # Phase 6: phone2 connects — both slots full, evict LRU
    [d3] = await testbed.connect(testbed.phone2)
    assert isinstance(d3, DisconnectAndAccept)

    # Phase 7: power-cycle peripheral — reconnect plan should target the 2 MRU
    plan = await testbed.power_cycle_peripheral()
    assert len(plan.targets) == 2

    # Threat model: clean baseline
    testbed.event_log.flush()
    assert testbed.event_log.no_threat_violations()
