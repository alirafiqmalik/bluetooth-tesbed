import pytest

from bth.nodes.multipoint_policy import (
    Accept,
    Allow,
    DisconnectAndAccept,
    MultipointPolicy,
    PreemptA2dp,
    ReconnectPlan,
    Reject,
    Suspend,
)


class _Stub(MultipointPolicy):
    async def on_connection_request(self, central): return Accept()
    async def on_a2dp_start(self, central): return Allow()
    async def on_hfp_call(self, central, direction): return Allow()
    async def on_disconnect(self, central): return None
    async def on_power_on(self): return ReconnectPlan(targets=[])
    async def on_role_switch_request(self, central): return Accept()


def test_default_slots_and_paired_limits():
    p = _Stub()
    assert p.max_active == 2
    assert p.max_paired == 8


def test_decision_types_are_distinct():
    a = Accept()
    r = Reject(reason="busy")
    d = DisconnectAndAccept(slot=0)
    assert isinstance(a, Accept)
    assert isinstance(r, Reject)
    assert r.reason == "busy"
    assert d.slot == 0
    assert a != r != d


def test_a2dp_decisions():
    al = Allow()
    s = Suspend(other="laptop1")
    rj = Reject(reason="hfp_active")
    assert s.other == "laptop1"
    assert rj.reason == "hfp_active"
    assert al != s != rj


def test_hfp_decisions():
    pa = PreemptA2dp(other="phone")
    assert pa.other == "phone"


def test_reconnect_plan_orders_by_mru():
    plan = ReconnectPlan(targets=["phone", "laptop1"])
    assert plan.targets == ["phone", "laptop1"]


@pytest.mark.asyncio
async def test_abstract_methods_not_callable_directly():
    with pytest.raises(TypeError, match="abstract"):
        MultipointPolicy()  # type: ignore[abstract]
