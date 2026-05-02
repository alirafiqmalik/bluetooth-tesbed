"""Node model — a configurable wrapper around a future bumble Device.

A Node is pure configuration; it does not own a bumble.Device or a Link until
the scenario fixture builds it. This separation keeps Node trivially testable
and lets scenarios decide transport (virtual vs bridged) at build time.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from bth.nodes.multipoint_policy import MultipointPolicy

_BD_ADDR_RE = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


class NodeRole(Enum):
    PERIPHERAL = "peripheral"
    CENTRAL = "central"


class IoCapability(Enum):
    DISPLAY_ONLY = "display_only"
    DISPLAY_YES_NO = "display_yes_no"
    KEYBOARD_ONLY = "keyboard_only"
    NO_INPUT_NO_OUTPUT = "no_input_no_output"
    KEYBOARD_DISPLAY = "keyboard_display"


@dataclass(frozen=True)
class PairingConfig:
    io_capability: IoCapability = IoCapability.DISPLAY_YES_NO
    allow_legacy: bool = False
    oob_data: Optional[bytes] = None


@dataclass
class Node:
    name: str
    address: str
    role: NodeRole
    profiles: frozenset[str] = frozenset()
    pairing: PairingConfig = field(default_factory=PairingConfig)
    policy: Optional["MultipointPolicy"] = None

    def __post_init__(self):
        if not _BD_ADDR_RE.match(self.address):
            raise ValueError(f"invalid BD_ADDR: {self.address!r}")
        if self.role is NodeRole.PERIPHERAL and self.policy is None:
            raise ValueError("peripheral node requires a multipoint policy")
