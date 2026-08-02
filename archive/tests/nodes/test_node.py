import pytest

from bth.nodes.node import IoCapability, Node, NodeRole, PairingConfig


def test_node_default_central():
    n = Node(name="phone", address="F0:F0:F0:F0:F0:10", role=NodeRole.CENTRAL)
    assert n.name == "phone"
    assert n.address == "F0:F0:F0:F0:F0:10"
    assert n.role is NodeRole.CENTRAL
    assert n.policy is None
    assert n.profiles == frozenset()
    assert n.pairing.io_capability is IoCapability.DISPLAY_YES_NO
    assert n.pairing.allow_legacy is False


def test_node_peripheral_requires_policy():
    with pytest.raises(ValueError, match="peripheral.*policy"):
        Node(name="hp", address="F0:F0:F0:F0:F0:01", role=NodeRole.PERIPHERAL, policy=None)


def test_node_address_validation():
    with pytest.raises(ValueError, match="BD_ADDR"):
        Node(name="bad", address="not-an-address", role=NodeRole.CENTRAL)


def test_pairing_config_legacy_opt_in():
    cfg = PairingConfig(io_capability=IoCapability.NO_INPUT_NO_OUTPUT, allow_legacy=True)
    n = Node(name="phone", address="F0:F0:F0:F0:F0:10", role=NodeRole.CENTRAL, pairing=cfg)
    assert n.pairing.allow_legacy is True
