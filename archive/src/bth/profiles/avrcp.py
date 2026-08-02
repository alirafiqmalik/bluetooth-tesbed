"""AVRCP (transport control) signaling — minimal signaling-layer model."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum


class AvrcpCommand(IntEnum):
    PLAY = 0x44
    PAUSE = 0x46
    STOP = 0x45
    NEXT = 0x4B
    PREVIOUS = 0x4C
    VOLUME_UP = 0x41
    VOLUME_DOWN = 0x42


@dataclass(frozen=True)
class AvrcpMessage:
    transaction: int
    command: AvrcpCommand


_HDR = struct.Struct(">BB")


def encode(msg: AvrcpMessage) -> bytes:
    return _HDR.pack(msg.transaction & 0xFF, int(msg.command) & 0xFF)


def decode(data: bytes) -> AvrcpMessage:
    t, c = _HDR.unpack_from(data, 0)
    return AvrcpMessage(transaction=t, command=AvrcpCommand(c))
