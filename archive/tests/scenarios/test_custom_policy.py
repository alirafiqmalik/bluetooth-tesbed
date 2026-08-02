"""Acceptance: custom MultipointPolicy subclasses can be registered.

Spec §13.5.
"""
import pytest

from bth.nodes.multipoint_policy import (
    Accept,
    Allow,
    MultipointPolicy,
    ReconnectPlan,
)


class _AlwaysRejectPolicy(MultipointPolicy):
    async def on_connection_request(self, central):
        from bth.nodes.multipoint_policy import Reject
        return Reject(reason="custom")
    async def on_a2dp_start(self, central): return Allow()
    async def on_hfp_call(self, central, direction): return Allow()
    async def on_disconnect(self, central): return None
    async def on_power_on(self): return ReconnectPlan(targets=[])
    async def on_role_switch_request(self, central): return Accept()


@pytest.mark.asyncio
async def test_custom_policy_can_replace_default(testbed):
    testbed.peripheral.policy = _AlwaysRejectPolicy()
    decisions = await testbed.connect(testbed.laptop1, testbed.phone, testbed.phone2)
    assert all(type(d).__name__ == "Reject" for d in decisions)
