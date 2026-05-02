from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.predicates import (
    acl,
    between,
    l2cap_signaling,
    lmp,
)
from bth.link.predicates import (
    dst as dst_p,
)
from bth.link.predicates import (
    encrypted as enc_p,
)
from bth.link.predicates import (
    src as src_p,
)


def _f(layer=FrameLayer.HCI_ACL, src="A", dst="B", encrypted=False, opcode=None):
    return DecodedFrame(layer=layer, src=src, dst=dst,
                        encrypted=encrypted, authenticated=False,
                        raw=b"", opcode=opcode)


def test_acl_matches_acl_layer():
    p = acl()
    assert p(_f(layer=FrameLayer.HCI_ACL)) is True
    assert p(_f(layer=FrameLayer.LMP)) is False


def test_acl_with_encrypted_flag():
    p = acl(encrypted=False)
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=False)) is True
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=True)) is False


def test_lmp_with_opcode():
    p = lmp(opcode=0x10)
    assert p(_f(layer=FrameLayer.LMP, opcode=0x10)) is True
    assert p(_f(layer=FrameLayer.LMP, opcode=0x11)) is False


def test_compose_and():
    p = acl() & enc_p(False)
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=False)) is True
    assert p(_f(layer=FrameLayer.HCI_ACL, encrypted=True)) is False


def test_compose_or():
    p = lmp(opcode=0x10) | lmp(opcode=0x11)
    assert p(_f(layer=FrameLayer.LMP, opcode=0x10)) is True
    assert p(_f(layer=FrameLayer.LMP, opcode=0x11)) is True
    assert p(_f(layer=FrameLayer.LMP, opcode=0x12)) is False


def test_compose_not():
    p = ~acl()
    assert p(_f(layer=FrameLayer.LMP)) is True
    assert p(_f(layer=FrameLayer.HCI_ACL)) is False


def test_src_dst_between():
    p = between("A", "B")
    assert p(_f(src="A", dst="B")) is True
    assert p(_f(src="B", dst="A")) is True
    assert p(_f(src="A", dst="C")) is False


def test_directed_src():
    p = src_p("A") & dst_p("B")
    assert p(_f(src="A", dst="B")) is True
    assert p(_f(src="B", dst="A")) is False


def test_l2cap_signaling_sugar():
    p = l2cap_signaling()
    assert p(_f(layer=FrameLayer.L2CAP_SIGNAL)) is True
    assert p(_f(layer=FrameLayer.L2CAP)) is False
