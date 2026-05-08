"""JSON-Lines structured event log.

Every state transition in the testbed (pairing, encryption, policy decision,
attacker primitive, threat-model check, etc.) emits one record. Records carry
a monotonic seq plus a clock-supplied t_ms, so ordering is preserved even
under FakeClock timing.
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Callable

from bth.observability.clock import Clock


class EventLog:
    def __init__(self, path: Path, clock: Clock) -> None:
        self.path = Path(path)
        self._clock = clock
        self._seq = 0
        self._records: list[dict[str, Any]] = []
        self._subscribers: list[Callable[[dict[str, Any]], None]] = []
        self._fh = self.path.open("w", buffering=1)

    def subscribe(self, callback: Callable[[dict[str, Any]], None]) -> None:
        self._subscribers.append(callback)

    def emit(self, kind: str, **fields: Any) -> None:
        rec: dict[str, Any] = {
            "t_ms": self._clock.now_ms(),
            "seq": self._seq,
            "kind": kind,
        }
        rec.update(fields)
        self._seq += 1
        self._records.append(rec)
        self._fh.write(json.dumps(rec) + "\n")
        for cb in self._subscribers:
            cb(rec)

    def flush(self) -> None:
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()

    def query(
        self, *, kind_prefix: str | None = None, kind: str | None = None
    ) -> Iterator[dict[str, Any]]:
        for r in self._records:
            if kind is not None and r["kind"] != kind:
                continue
            if kind_prefix is not None and not r["kind"].startswith(kind_prefix):
                continue
            yield r

    def no_threat_violations(self) -> bool:
        return not any(self.query(kind="threat_model.violation"))
