"""Per-device link-key cache.

Mirrors what a real BR/EDR host stack stores in /var/lib/bluetooth on Linux.
Configurable per-scenario as fresh / primed / partially-primed (the last is
the relevant case for cross-host link-key-reuse experiments in multipoint).
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class LinkKeyEntry:
    address: str
    key: bytes
    key_type: str


class LinkKeyCache:
    def __init__(self) -> None:
        self._store: dict[str, LinkKeyEntry] = {}

    @staticmethod
    def _norm(address: str) -> str:
        return address.upper()

    def put(self, address: str, key: bytes, *, key_type: str) -> None:
        if len(key) != 16:
            raise ValueError("link key must be 16 bytes")
        a = self._norm(address)
        self._store[a] = LinkKeyEntry(address=a, key=key, key_type=key_type)

    def get(self, address: str) -> LinkKeyEntry | None:
        return self._store.get(self._norm(address))

    def remove(self, address: str) -> None:
        self._store.pop(self._norm(address), None)

    def entries(self) -> Iterator[LinkKeyEntry]:
        return iter(self._store.values())

    @classmethod
    def partially_primed(cls, keys: Mapping[str, bytes], *, key_type: str) -> LinkKeyCache:
        c = cls()
        for addr, k in keys.items():
            c.put(addr, k, key_type=key_type)
        return c
