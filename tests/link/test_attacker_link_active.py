import asyncio
import pytest
from bth.link.attacker_link import AttackerLink, DispatchOutcome
from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.predicates import acl, lmp


def _f(**kw):
    defaults = dict(layer=FrameLayer.HCI_ACL, src="A", dst="B",
                    encrypted=False, authenticated=False, raw=b"\x00")
    defaults.update(kw)
    return DecodedFrame(**defaults)


def test_drop_suppresses_delivery():
    link = AttackerLink()
    link.drop(acl())
    out = link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    assert out is DispatchOutcome.DROPPED


def test_drop_does_not_affect_non_matching():
    link = AttackerLink()
    link.drop(acl())
    out = link._dispatch(_f(layer=FrameLayer.LMP))
    assert out is DispatchOutcome.DELIVERED


def test_reroute_changes_destination():
    link = AttackerLink()
    link.reroute(acl(), new_dst="C")
    out = link._dispatch(_f(src="A", dst="B"))
    assert out is DispatchOutcome.REROUTED
    assert link.last_outgoing.dst == "C"
    assert link.last_outgoing.src == "A"


@pytest.mark.asyncio
async def test_delay_holds_then_releases():
    link = AttackerLink()
    delivered: list[DecodedFrame] = []
    link.tap(acl(), delivered.append)
    link.delay(acl(), ms=50)
    out = link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    assert out is DispatchOutcome.DELAYED
    assert delivered == []
    await link._tick(ms=50)
    assert len(delivered) == 1


def test_reorder_buffers_until_n_others_pass():
    link = AttackerLink()
    delivered = []
    link.tap(lmp() | acl(), delivered.append)
    link.reorder(acl(), after=2)
    link._dispatch(_f(layer=FrameLayer.HCI_ACL, src="A1"))
    link._dispatch(_f(layer=FrameLayer.LMP))
    assert delivered[-1].layer is FrameLayer.LMP
    link._dispatch(_f(layer=FrameLayer.LMP))
    assert delivered[-1].layer is FrameLayer.HCI_ACL
    assert delivered[-1].src == "A1"
