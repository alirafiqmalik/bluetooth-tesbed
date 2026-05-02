import pytest

from bth.nodes.multipoint_policy import Allow, PreemptA2dp, Suspend


@pytest.mark.asyncio
async def test_pair_all_sets_link_keys(testbed):
    await testbed.pair_all()
    p = testbed.peripheral
    for c in (testbed.laptop1, testbed.phone, testbed.phone2):
        level = testbed.link.protection.get((p.address, c.address))
        assert level.name in ("ENCRYPTED", "ENCRYPTED_AUTHENTICATED")


@pytest.mark.asyncio
async def test_connect_two_centrals_active(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    snap = testbed.snapshot()
    assert snap["active_centrals"] == ["laptop1", "phone"]


@pytest.mark.asyncio
async def test_a2dp_start_first_allows(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    decision = await testbed.a2dp_start(testbed.laptop1)
    assert decision == Allow()


@pytest.mark.asyncio
async def test_a2dp_start_second_suspends_first(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    decision = await testbed.a2dp_start(testbed.phone)
    assert decision == Suspend(other="laptop1")


@pytest.mark.asyncio
async def test_hfp_call_preempts_a2dp(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    decision = await testbed.hfp_call(testbed.phone, direction="incoming")
    assert decision == PreemptA2dp(other="laptop1")


@pytest.mark.asyncio
async def test_power_cycle_reconnects_two_mru(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    await testbed.connect(testbed.phone, testbed.phone2)
    plan = await testbed.power_cycle_peripheral()
    assert plan.targets[:2] == ["phone2", "phone"]
