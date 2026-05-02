import pytest

from bth.link.attacker_link import AttackerLink
from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.exceptions import ThreatModelViolation


def _f(encrypted=False, authenticated=False, src="A", dst="B"):
    return DecodedFrame(
        layer=FrameLayer.HCI_ACL, src=src, dst=dst,
        encrypted=encrypted, authenticated=authenticated, raw=b"\x00\x01",
    )


def test_forge_unprotected_allowed():
    link = AttackerLink()
    link.forge(src="A", dst="B", layer=FrameLayer.HCI_ACL, payload=b"\x00")
    assert link.last_outgoing is not None
    assert link.last_outgoing.src == "A"


def test_forge_against_protected_pair_raises():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    with pytest.raises(ThreatModelViolation, match="ENCRYPTED_AUTHENTICATED"):
        link.forge(src="A", dst="B", layer=FrameLayer.HCI_ACL, payload=b"\x00")


def test_forge_against_protected_unsafe_succeeds():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    link.forge(src="A", dst="B", layer=FrameLayer.HCI_ACL, payload=b"\x00", unsafe=True)
    assert link.last_outgoing is not None


def test_rewrite_blocked_on_protected():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=False)
    link.protection.on_encryption_enabled(("A", "B"))
    captured = _f(encrypted=True)
    with pytest.raises(ThreatModelViolation, match="ENCRYPTED"):
        link.rewrite_frame(captured, mutator=lambda f: f)


def test_rewrite_allowed_on_unprotected():
    link = AttackerLink()
    captured = _f(encrypted=False)
    out = link.rewrite_frame(captured, mutator=lambda f: f)
    assert out.src == "A"


def test_replay_always_allowed_logs_protection_level():
    link = AttackerLink()
    link.protection.on_pairing_complete(("A", "B"), authenticated=True)
    link.protection.on_encryption_enabled(("A", "B"))
    captured = _f(encrypted=True, authenticated=True)
    notes: list[dict] = []
    link.on_primitive_log(notes.append)
    link.replay(captured)
    assert link.last_outgoing is not None
    assert any(
        n["primitive"] == "replay" and "encrypted_authenticated" in str(n).lower()
        for n in notes
    )
