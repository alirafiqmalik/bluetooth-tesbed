import pytest
from bth.link.decoders import (
    DecodedFrame, FrameLayer,
    decode_hci_acl, decode_lmp,
)


def test_decoded_frame_basic_fields():
    df = DecodedFrame(
        layer=FrameLayer.HCI_ACL,
        src="F0:F0:F0:F0:F0:01",
        dst="F0:F0:F0:F0:F0:02",
        encrypted=False,
        authenticated=False,
        raw=b"\x00\x01\x02",
    )
    assert df.src == "F0:F0:F0:F0:F0:01"
    assert df.layer is FrameLayer.HCI_ACL
    assert df.encrypted is False


def test_decode_hci_acl_handle_and_flags():
    raw = bytes([0x42, 0x20, 0x08, 0x00]) + b"\x00" * 8
    decoded = decode_hci_acl(raw, src="F0:F0:F0:F0:F0:01", dst="F0:F0:F0:F0:F0:02",
                             encrypted=False, authenticated=False)
    assert decoded.handle == 0x0042
    assert decoded.payload == b"\x00" * 8
    assert decoded.layer is FrameLayer.HCI_ACL


def test_decode_lmp_opcode():
    raw = bytes([0x21, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00])
    decoded = decode_lmp(raw)
    assert decoded.opcode == 0x10
    assert decoded.layer is FrameLayer.LMP
