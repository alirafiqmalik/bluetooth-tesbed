"""Decoded packet views.

Predicates match against these typed views, not raw bytes. We deliberately
keep the view minimal — only the fields predicates need — and expose `raw`
for cases where deeper inspection is required. This keeps the predicate
language small and the decoder fast.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class FrameLayer(Enum):
    HCI_CMD = "hci_cmd"
    HCI_EVT = "hci_evt"
    HCI_ACL = "hci_acl"
    HCI_SCO = "hci_sco"
    LMP = "lmp"
    L2CAP = "l2cap"
    L2CAP_SIGNAL = "l2cap_signal"
    AVDTP_SIGNAL = "avdtp_signal"
    AVRCP = "avrcp"
    HFP_AT = "hfp_at"
    SDP = "sdp"
    SSP_EVENT = "ssp_event"


@dataclass(frozen=True)
class DecodedFrame:
    layer: FrameLayer
    src: str
    dst: str
    encrypted: bool
    authenticated: bool
    raw: bytes
    handle: Optional[int] = None
    opcode: Optional[int] = None
    payload: bytes = b""
    extras: dict = field(default_factory=dict)


def decode_hci_acl(raw: bytes, *, src: str, dst: str,
                   encrypted: bool, authenticated: bool) -> DecodedFrame:
    if len(raw) < 4:
        raise ValueError("ACL header truncated")
    hdr = struct.unpack_from("<HH", raw, 0)
    handle_and_flags, length = hdr
    handle = handle_and_flags & 0x0FFF
    payload = raw[4 : 4 + length]
    return DecodedFrame(
        layer=FrameLayer.HCI_ACL,
        src=src, dst=dst,
        encrypted=encrypted, authenticated=authenticated,
        raw=raw, handle=handle, payload=payload,
    )


def decode_lmp(raw: bytes) -> DecodedFrame:
    if len(raw) < 1:
        raise ValueError("LMP packet empty")
    opcode = (raw[0] >> 1) & 0x7F
    return DecodedFrame(
        layer=FrameLayer.LMP,
        src="", dst="",
        encrypted=False, authenticated=False,
        raw=raw, opcode=opcode, payload=raw[1:],
    )
