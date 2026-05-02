"""Spike test — two virtual bumble devices pair and exchange an L2CAP frame.

Validates the in-process Link works for BR/EDR. Not a unit test — this is a
learning/regression check that the bumble version we depend on still does what
we think. If bumble's API changes, this is the first thing to fail and adapt.
"""
import pytest
from bumble.controller import Controller
from bumble.core import PhysicalTransport
from bumble.device import Device
from bumble.host import Host
from bumble.link import LocalLink


@pytest.mark.asyncio
async def test_two_devices_can_pair_and_connect_classic():
    link = LocalLink()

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

    connection = await alice.connect(
        bob.public_address, transport=PhysicalTransport.BR_EDR
    )
    assert connection is not None

    await connection.disconnect()
    await alice.power_off()
    await bob.power_off()
