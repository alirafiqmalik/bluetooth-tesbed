import pytest

from bth.nodes.node import NodeRole


@pytest.mark.asyncio
async def test_default_testbed_has_four_nodes(testbed):
    assert {n.name for n in testbed.nodes} == {"peripheral", "laptop1", "phone", "phone2"}


@pytest.mark.asyncio
async def test_default_testbed_peripheral_has_policy(testbed):
    p = testbed.peripheral
    assert p.role is NodeRole.PERIPHERAL
    assert p.policy is not None


@pytest.mark.asyncio
async def test_default_testbed_centrals_have_default_io_capability(testbed):
    for c in (testbed.laptop1, testbed.phone, testbed.phone2):
        assert c.role is NodeRole.CENTRAL
        assert c.pairing.allow_legacy is False


@pytest.mark.asyncio
async def test_default_testbed_attacker_link_present(testbed):
    assert testbed.link is not None
    assert testbed.event_log is not None
