"""Integration test: AttackerLink sees real bumble HCI ACL traffic.

Verifies that when two bumble Controllers communicate over AttackerLink,
tap() callbacks receive at least one ACL frame during a BR/EDR L2CAP
channel setup.
"""
import pytest
from bumble.controller import Controller
from bumble.core import PhysicalTransport
from bumble.device import Device
from bumble.host import Host
import bumble.l2cap as l2cap

from bth.link.attacker_link import AttackerLink
from bth.link.predicates import acl


@pytest.mark.asyncio
async def test_attacker_link_observes_real_bumble_acl_traffic():
    link = AttackerLink()
    seen: list = []
    link.tap(acl(), seen.append)

    ctrl_alice = Controller(
        "alice-ctrl", link=link, public_address="F0:F0:F0:F0:F0:01"
    )
    ctrl_bob = Controller(
        "bob-ctrl", link=link, public_address="F0:F0:F0:F0:F0:02"
    )

    host_alice = Host(controller_source=ctrl_alice, controller_sink=ctrl_alice)
    host_bob = Host(controller_source=ctrl_bob, controller_sink=ctrl_bob)

    alice = Device(name="alice", host=host_alice)
    bob = Device(name="bob", host=host_bob)

    alice.classic_enabled = True
    alice.le_enabled = False
    bob.classic_enabled = True
    bob.le_enabled = False

    await alice.power_on()
    await bob.power_on()

    conn = await alice.connect(bob.public_address, transport=PhysicalTransport.BR_EDR)
    assert conn is not None

    # Open an L2CAP channel — this triggers ACL data exchange.
    spec = l2cap.ClassicChannelSpec(psm=0x1001)
    bob.create_l2cap_server(spec=spec, handler=lambda ch: None)
    chan = await alice.create_l2cap_channel(connection=conn, spec=spec)
    assert chan is not None

    await conn.disconnect()
    await alice.power_off()
    await bob.power_off()

    assert len(seen) > 0, "AttackerLink should observe at least one ACL frame"
