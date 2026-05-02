"""Default multipoint policy modeled on widely-observed consumer headphones.

Behavior:
- 2 simultaneous active slots, evict LRU on third connect when full
- HFP call from any host preempts A2DP on the other slot
- Last-active host wins A2DP source contention
- On power-on, attempt reconnect to the two MRU paired centrals
"""
from __future__ import annotations

from collections import OrderedDict

from bth.nodes.multipoint_policy import (
    A2dpDecision,
    Accept,
    Allow,
    ConnectionDecision,
    DisconnectAndAccept,
    HfpDecision,
    MultipointPolicy,
    PreemptA2dp,
    ReconnectPlan,
    RoleSwitchDecision,
    Suspend,
)


class CommonConsumerPolicy(MultipointPolicy):
    def __init__(self):
        # active slot list, oldest at index 0 (LRU); MRU at end
        self._active: list[str] = []
        # central name -> currently streaming A2DP?
        self._a2dp_streaming: dict[str, bool] = {}
        # central name -> currently in HFP call?
        self._hfp_active: dict[str, bool] = {}
        # full MRU history of paired devices (most recent first)
        self._mru_history: OrderedDict[str, None] = OrderedDict()

    def _touch_mru(self, central: str) -> None:
        # remove and re-insert at end to mark MRU
        self._mru_history.pop(central, None)
        self._mru_history[central] = None

    async def on_connection_request(self, central: str) -> ConnectionDecision:
        self._touch_mru(central)
        if central in self._active:
            return Accept()
        if len(self._active) < self.max_active:
            self._active.append(central)
            return Accept()
        # full — evict LRU (slot 0)
        evicted_slot = 0
        evicted = self._active[evicted_slot]
        self._active.pop(evicted_slot)
        self._a2dp_streaming.pop(evicted, None)
        self._hfp_active.pop(evicted, None)
        self._active.append(central)
        return DisconnectAndAccept(slot=evicted_slot)

    async def on_a2dp_start(self, central: str) -> A2dpDecision:
        if central in self._active:
            self._active.remove(central)
            self._active.append(central)
        self._touch_mru(central)
        others_streaming = [c for c, s in self._a2dp_streaming.items() if s and c != central]
        self._a2dp_streaming[central] = True
        if others_streaming:
            other = others_streaming[0]
            self._a2dp_streaming[other] = False
            return Suspend(other=other)
        return Allow()

    async def on_hfp_call(self, central: str, direction: str) -> HfpDecision:
        if central in self._active:
            self._active.remove(central)
            self._active.append(central)
        self._touch_mru(central)
        others_streaming = [c for c, s in self._a2dp_streaming.items() if s and c != central]
        self._hfp_active[central] = True
        if others_streaming:
            other = others_streaming[0]
            self._a2dp_streaming[other] = False
            return PreemptA2dp(other=other)
        return Allow()

    async def on_disconnect(self, central: str) -> None:
        if central in self._active:
            self._active.remove(central)
        self._a2dp_streaming.pop(central, None)
        self._hfp_active.pop(central, None)

    async def on_power_on(self) -> ReconnectPlan:
        mru_order = list(reversed(self._mru_history.keys()))
        return ReconnectPlan(targets=mru_order[: self.max_active])

    async def on_role_switch_request(self, central: str) -> RoleSwitchDecision:
        return Accept()
