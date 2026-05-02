"""Legacy (pre-2.1, PIN-based) pairing.

Off by default. Enabled per-Node via PairingConfig.allow_legacy=True. Used for
SSP->legacy downgrade experiments where the attacker forces both sides to
negotiate down to PIN pairing.

The actual handshake is driven by bumble's existing legacy pairing code; this
module is a thin typed wrapper that carries the PIN policy onto the Node.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional


@dataclass(frozen=True)
class LegacyPinPolicy:
    """How to choose a PIN for a given peer."""

    _fixed: str | None = None
    _per_peer: dict[str, str] | None = None

    @classmethod
    def fixed(cls, pin: str) -> "LegacyPinPolicy":
        return cls(_fixed=pin)

    @classmethod
    def per_peer(cls, mapping: Mapping[str, str]) -> "LegacyPinPolicy":
        return cls(_per_peer={k.upper(): v for k, v in mapping.items()})

    def pin_for_peer(self, address: str) -> Optional[str]:
        if self._fixed is not None:
            return self._fixed
        if self._per_peer is not None:
            return self._per_peer.get(address.upper())
        return None


@dataclass
class LegacyPairing:
    allow: bool
    pin_policy: LegacyPinPolicy | None

    def __post_init__(self):
        if self.allow and self.pin_policy is None:
            raise ValueError("legacy pairing enabled but no pin_policy provided")
