"""Decoder-aware predicate language.

Predicates are callables (DecodedFrame) -> bool with operator overloads for
composition. Operator overloads return new Predicate wrappers so chaining
stays readable: `acl() & encrypted(False)`, `~lmp(opcode=0x10)`, etc.
"""
from __future__ import annotations

from typing import Callable

from bth.link.decoders import DecodedFrame, FrameLayer


class Predicate:
    def __init__(self, fn: Callable[[DecodedFrame], bool]) -> None:
        self._fn = fn

    def __call__(self, frame: DecodedFrame) -> bool:
        return self._fn(frame)

    def __and__(self, other: "Predicate") -> "Predicate":
        return Predicate(lambda f: self(f) and other(f))

    def __or__(self, other: "Predicate") -> "Predicate":
        return Predicate(lambda f: self(f) or other(f))

    def __invert__(self) -> "Predicate":
        return Predicate(lambda f: not self(f))


def _layer(layer: FrameLayer) -> Predicate:
    return Predicate(lambda f: f.layer is layer)


def acl(*, encrypted: bool | None = None) -> Predicate:
    base = _layer(FrameLayer.HCI_ACL)
    if encrypted is None:
        return base
    return base & Predicate(lambda f: f.encrypted is encrypted)


def lmp(*, opcode: int | None = None) -> Predicate:
    base = _layer(FrameLayer.LMP)
    if opcode is None:
        return base
    return base & Predicate(lambda f: f.opcode == opcode)


def l2cap_signaling() -> Predicate:
    return _layer(FrameLayer.L2CAP_SIGNAL)


def avdtp_signal(*, cmd: int | None = None) -> Predicate:
    base = _layer(FrameLayer.AVDTP_SIGNAL)
    if cmd is None:
        return base
    return base & Predicate(lambda f: f.opcode == cmd)


def hfp_at(*, command: str | None = None) -> Predicate:
    base = _layer(FrameLayer.HFP_AT)
    if command is None:
        return base
    return base & Predicate(lambda f: f.extras.get("command") == command)


def src(addr: str) -> Predicate:
    a = addr.upper()
    return Predicate(lambda f: f.src.upper() == a)


def dst(addr: str) -> Predicate:
    a = addr.upper()
    return Predicate(lambda f: f.dst.upper() == a)


def between(addr_a: str, addr_b: str) -> Predicate:
    a = addr_a.upper()
    b = addr_b.upper()
    return Predicate(lambda f:
        (f.src.upper() == a and f.dst.upper() == b) or
        (f.src.upper() == b and f.dst.upper() == a)
    )


def encrypted(value: bool) -> Predicate:
    return Predicate(lambda f: f.encrypted is value)


def authenticated(value: bool) -> Predicate:
    return Predicate(lambda f: f.authenticated is value)
