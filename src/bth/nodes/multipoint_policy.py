"""MultipointPolicy ABC and decision types.

Decisions are simple frozen dataclasses — explicit value types make policy
behavior trivially diffable in event logs and assertions, and keep policy
implementations free of None-vs-enum ambiguity.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Accept:
    pass


@dataclass(frozen=True)
class Reject:
    reason: str = ""


@dataclass(frozen=True)
class DisconnectAndAccept:
    slot: int


@dataclass(frozen=True)
class Allow:
    pass


@dataclass(frozen=True)
class Suspend:
    other: str  # name of the other central whose A2DP is suspended


@dataclass(frozen=True)
class PreemptA2dp:
    other: str  # name of the central whose A2DP is preempted


@dataclass(frozen=True)
class ReconnectPlan:
    targets: list[str]  # central names in order of attempt


ConnectionDecision = Accept | Reject | DisconnectAndAccept
A2dpDecision = Allow | Suspend | Reject
HfpDecision = Allow | PreemptA2dp | Reject
RoleSwitchDecision = Accept | Reject


class MultipointPolicy(ABC):
    """Pluggable peripheral-side multipoint arbitration policy.

    Implementations decide which centrals get connected, which owns A2DP,
    how HFP preempts, what to reconnect on power-on, etc. Hooks are async
    so policies can do whatever introspection they need.
    """

    max_active: int = 2
    max_paired: int = 8

    @abstractmethod
    async def on_connection_request(self, central: str) -> ConnectionDecision: ...

    @abstractmethod
    async def on_a2dp_start(self, central: str) -> A2dpDecision: ...

    @abstractmethod
    async def on_hfp_call(self, central: str, direction: str) -> HfpDecision: ...

    @abstractmethod
    async def on_disconnect(self, central: str) -> None: ...

    @abstractmethod
    async def on_power_on(self) -> ReconnectPlan: ...

    @abstractmethod
    async def on_role_switch_request(self, central: str) -> RoleSwitchDecision: ...
