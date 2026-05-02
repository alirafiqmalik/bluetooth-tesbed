"""Protection-level tracker.

Watches pairing/encryption state transitions per link pair and reports the
current protection level for predicate-driven threat-model checks.
"""
from __future__ import annotations

from enum import Enum


class ProtectionLevel(Enum):
    NONE = "none"
    ENCRYPTED = "encrypted"
    ENCRYPTED_AUTHENTICATED = "encrypted_authenticated"


def _normalize(pair: tuple[str, str]) -> tuple[str, str]:
    a, b = pair[0].upper(), pair[1].upper()
    return (a, b) if a <= b else (b, a)


class ProtectionTracker:
    def __init__(self) -> None:
        self._levels: dict[tuple[str, str], ProtectionLevel] = {}
        self._authenticated: dict[tuple[str, str], bool] = {}

    def on_pairing_complete(self, pair: tuple[str, str], *, authenticated: bool) -> None:
        key = _normalize(pair)
        self._authenticated[key] = authenticated

    def on_encryption_enabled(self, pair: tuple[str, str]) -> None:
        key = _normalize(pair)
        if self._authenticated.get(key, False):
            self._levels[key] = ProtectionLevel.ENCRYPTED_AUTHENTICATED
        else:
            self._levels[key] = ProtectionLevel.ENCRYPTED

    def on_disconnect(self, pair: tuple[str, str]) -> None:
        key = _normalize(pair)
        self._levels.pop(key, None)
        self._authenticated.pop(key, None)

    def get(self, pair: tuple[str, str]) -> ProtectionLevel:
        return self._levels.get(_normalize(pair), ProtectionLevel.NONE)
