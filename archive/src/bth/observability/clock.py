"""Clock abstraction.

FakeClock is the default in virtual scenarios so attacker timing primitives
(`delay`, `reorder`) produce deterministic event-log ordering. RealClock is
used when the testbed is bridged to real hardware (Plan B).
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import Protocol


class Clock(Protocol):
    def now_ms(self) -> int: ...
    async def sleep(self, ms: int) -> None: ...


class RealClock:
    def __init__(self) -> None:
        self._origin = time.monotonic()

    def now_ms(self) -> int:
        return int((time.monotonic() - self._origin) * 1000)

    async def sleep(self, ms: int) -> None:
        await asyncio.sleep(ms / 1000.0)


class FakeClock:
    def __init__(self) -> None:
        self._now_ms = 0
        self._on_sleep: list[Callable[[int], None]] = []

    def now_ms(self) -> int:
        return self._now_ms

    def advance(self, ms: int) -> None:
        self._now_ms += ms

    def set_to(self, ms: int) -> None:
        self._now_ms = ms

    def on_sleep(self, hook: Callable[[int], None]) -> None:
        self._on_sleep.append(hook)

    async def sleep(self, ms: int) -> None:
        for h in self._on_sleep:
            h(ms)
        self.advance(ms)
