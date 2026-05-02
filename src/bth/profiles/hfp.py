"""HFP AT-command signaling + opaque SCO/eSCO voice tokens."""
from __future__ import annotations

import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class HfpAt:
    command: str
    args: str = ""


@dataclass(frozen=True)
class ScoToken:
    seq: int
    source: str
    payload_size_bytes: int


def encode_at(msg: HfpAt) -> bytes:
    if msg.args:
        return f"{msg.command}={msg.args}\r".encode("ascii")
    return f"{msg.command}\r".encode("ascii")


def decode_at(data: bytes) -> HfpAt:
    text = data.decode("ascii", errors="strict").rstrip("\r\n")
    if not text.startswith("AT"):
        raise ValueError(f"not an AT command: {text!r}")
    if "=" in text:
        cmd, args = text.split("=", 1)
        return HfpAt(command=cmd, args=args)
    return HfpAt(command=text, args="")


def encode_sco(tok: ScoToken) -> bytes:
    src = tok.source.encode("utf-8")
    return struct.pack(">II B", tok.seq, tok.payload_size_bytes, len(src)) + src


def decode_sco(data: bytes) -> ScoToken:
    seq, size, src_len = struct.unpack_from(">II B", data, 0)
    src = data[9 : 9 + src_len].decode("utf-8")
    return ScoToken(seq=seq, source=src, payload_size_bytes=size)
