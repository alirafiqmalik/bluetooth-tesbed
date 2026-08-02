"""A2DP signaling (AVDTP) plus opaque media tokens.

We encode AVDTP signaling messages spec-faithfully (transaction label, signal
identifier, optional payload) so attacker primitives can intercept and rewrite
them. Media bytes are opaque tokens — small tagged records carrying source +
sequence + claimed-size, enough for the attacker to drop/replay/forge tokens
without us implementing a codec.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum


class AvdtpCommand(IntEnum):
    DISCOVER = 0x01
    GET_CAPABILITIES = 0x02
    SET_CONFIGURATION = 0x03
    OPEN = 0x06
    START = 0x07
    SUSPEND = 0x09
    CLOSE = 0x08


@dataclass(frozen=True)
class AvdtpSignal:
    transaction: int
    command: AvdtpCommand
    seid: int


@dataclass(frozen=True)
class MediaToken:
    seq: int
    source: str
    payload_size_bytes: int


_AVDTP_HDR = struct.Struct(">BBB")


def encode_avdtp_signal(sig: AvdtpSignal) -> bytes:
    return _AVDTP_HDR.pack(sig.transaction & 0xFF, int(sig.command) & 0xFF, sig.seid & 0xFF)


def decode_avdtp_signal(data: bytes) -> AvdtpSignal:
    t, c, s = _AVDTP_HDR.unpack_from(data, 0)
    return AvdtpSignal(transaction=t, command=AvdtpCommand(c), seid=s)


def encode_media_token(tok: MediaToken) -> bytes:
    src = tok.source.encode("utf-8")
    return struct.pack(">II B", tok.seq, tok.payload_size_bytes, len(src)) + src


def decode_media_token(data: bytes) -> MediaToken:
    seq, size, src_len = struct.unpack_from(">II B", data, 0)
    src = data[9 : 9 + src_len].decode("utf-8")
    return MediaToken(seq=seq, source=src, payload_size_bytes=size)
