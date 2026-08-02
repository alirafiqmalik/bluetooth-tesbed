import pytest

from bth.link.attacker_link import AttackerLink
from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.predicates import acl


def _f(**kw):
    defaults = dict(layer=FrameLayer.HCI_ACL, src="A", dst="B",
                    encrypted=False, authenticated=False, raw=b"\x00")
    defaults.update(kw)
    return DecodedFrame(**defaults)


def test_tap_invoked_for_matching_frames():
    link = AttackerLink()
    seen: list[DecodedFrame] = []
    link.tap(acl(), seen.append)
    link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    link._dispatch(_f(layer=FrameLayer.LMP))
    link._dispatch(_f(layer=FrameLayer.HCI_ACL))
    assert len(seen) == 2


def test_tap_not_invoked_for_non_matching():
    link = AttackerLink()
    seen = []
    link.tap(acl(), seen.append)
    link._dispatch(_f(layer=FrameLayer.LMP))
    assert seen == []


@pytest.mark.asyncio
async def test_observe_async_iterates_matching_frames():
    link = AttackerLink()

    async def producer():
        link._dispatch(_f(layer=FrameLayer.HCI_ACL, src="A"))
        link._dispatch(_f(layer=FrameLayer.LMP))
        link._dispatch(_f(layer=FrameLayer.HCI_ACL, src="B"))
        link._observe_close()

    import asyncio
    collected = []
    async def collect():
        async for f in link.observe(acl()):
            collected.append(f)

    await asyncio.gather(collect(), producer())
    assert len(collected) == 2
    assert collected[0].src == "A"
    assert collected[1].src == "B"


def test_snapshot_includes_protection_state():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    snap = link.snapshot()
    assert "protection" in snap
    assert snap["protection"][("A", "B")].name == "ENCRYPTED_AUTHENTICATED" or \
           snap["protection"][("A", "B")].value == "encrypted_authenticated"
