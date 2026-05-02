import pytest

from bth.nodes.common_consumer_policy import CommonConsumerPolicy
from bth.nodes.multipoint_policy import (
    Accept,
    Allow,
    DisconnectAndAccept,
    PreemptA2dp,
    ReconnectPlan,
    Suspend,
)


@pytest.fixture
def policy():
    return CommonConsumerPolicy()


@pytest.mark.asyncio
async def test_first_connection_accepted(policy):
    assert await policy.on_connection_request("laptop1") == Accept()


@pytest.mark.asyncio
async def test_third_connection_evicts_lru(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_a2dp_start("laptop1")
    await policy.on_connection_request("phone")
    decision = await policy.on_connection_request("phone2")
    assert isinstance(decision, DisconnectAndAccept)
    assert decision.slot == 0


@pytest.mark.asyncio
async def test_a2dp_start_suspends_other_active(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_a2dp_start("laptop1")
    decision = await policy.on_a2dp_start("phone")
    assert decision == Suspend(other="laptop1")


@pytest.mark.asyncio
async def test_a2dp_start_no_other_streaming_allows(policy):
    await policy.on_connection_request("laptop1")
    decision = await policy.on_a2dp_start("laptop1")
    assert decision == Allow()


@pytest.mark.asyncio
async def test_hfp_call_preempts_other_a2dp(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_a2dp_start("laptop1")
    decision = await policy.on_hfp_call("phone", direction="incoming")
    assert decision == PreemptA2dp(other="laptop1")


@pytest.mark.asyncio
async def test_hfp_call_no_other_a2dp_allows(policy):
    await policy.on_connection_request("laptop1")
    decision = await policy.on_hfp_call("laptop1", direction="incoming")
    assert decision == Allow()


@pytest.mark.asyncio
async def test_disconnect_releases_slot(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_disconnect("laptop1")
    assert await policy.on_connection_request("phone2") == Accept()


@pytest.mark.asyncio
async def test_power_on_reconnect_plan_uses_mru_top_two(policy):
    await policy.on_connection_request("laptop1")
    await policy.on_a2dp_start("laptop1")
    await policy.on_connection_request("phone")
    await policy.on_a2dp_start("phone")
    await policy.on_disconnect("laptop1")
    await policy.on_disconnect("phone")
    await policy.on_connection_request("phone2")
    await policy.on_a2dp_start("phone2")
    await policy.on_disconnect("phone2")

    plan = await policy.on_power_on()
    assert plan == ReconnectPlan(targets=["phone2", "phone"])


@pytest.mark.asyncio
async def test_role_switch_always_accepted(policy):
    assert await policy.on_role_switch_request("laptop1") == Accept()
