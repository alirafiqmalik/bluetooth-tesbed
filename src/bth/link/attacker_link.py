"""AttackerLink — programmable in-process radio for the testbed.

In v0 this is a standalone class with `_dispatch(frame)` for tests. In a later
task we subclass bumble's LocalLink and wire `_dispatch` to bumble's actual
per-packet path. Keeping the class testable in isolation first lets us nail
down the API without bumble integration noise.
"""
from __future__ import annotations

import asyncio
from typing import AsyncIterator, Callable, Optional

from bth.link.decoders import DecodedFrame
from bth.link.predicates import Predicate
from bth.link.protection import ProtectionLevel, ProtectionTracker


class _Tap:
    __slots__ = ("predicate", "callback")

    def __init__(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self.predicate = predicate
        self.callback = callback


class _Observer:
    def __init__(self, predicate: Predicate) -> None:
        self.predicate = predicate
        self.queue: asyncio.Queue[DecodedFrame | None] = asyncio.Queue()


class AttackerLink:
    def __init__(self) -> None:
        self._taps: list[_Tap] = []
        self._observers: list[_Observer] = []
        self.protection = ProtectionTracker()

    def tap(self, predicate: Predicate, callback: Callable[[DecodedFrame], None]) -> None:
        self._taps.append(_Tap(predicate, callback))

    def observe(self, predicate: Predicate) -> AsyncIterator[DecodedFrame]:
        obs = _Observer(predicate)
        self._observers.append(obs)
        return self._iterate(obs)

    async def _iterate(self, obs: _Observer) -> AsyncIterator[DecodedFrame]:
        while True:
            item = await obs.queue.get()
            if item is None:
                return
            yield item

    def snapshot(self) -> dict:
        return {
            "protection": {
                pair: self.protection.get(pair)
                for pair in self.protection._levels.keys()
            },
            "taps": len(self._taps),
            "observers": len(self._observers),
        }

    def _dispatch(self, frame: DecodedFrame) -> None:
        for t in self._taps:
            if t.predicate(frame):
                t.callback(frame)
        for o in list(self._observers):
            if o.predicate(frame):
                o.queue.put_nowait(frame)

    def _observe_close(self) -> None:
        for o in self._observers:
            o.queue.put_nowait(None)
        self._observers.clear()
