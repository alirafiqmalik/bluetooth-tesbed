"""Attacker transcript recorder.

Subscribes to AttackerLink frame taps and EventLog records, writes a
unified JSONL transcript, and renders a human-readable text view at
close().
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bth.link.decoders import DecodedFrame
from bth.link.predicates import acl
from bth.observability.event_log import EventLog


class TranscriptRecorder:
    def __init__(
        self,
        work_dir: Path,
        link: Any,
        event_log: EventLog,
        name_by_addr: dict[str, str],
    ) -> None:
        self._work_dir = Path(work_dir)
        self._work_dir.mkdir(parents=True, exist_ok=True)
        self._event_log = event_log
        self._name_by_addr = dict(name_by_addr)
        self._records: list[dict[str, Any]] = []
        self._fh = (self._work_dir / "transcript.jsonl").open("w", buffering=1)
        self._seen_encrypted_pairs: set[tuple[str, str]] = set()
        link.tap(acl(), self.on_frame)

    def _name(self, addr: str) -> str:
        return self._name_by_addr.get(addr, addr)

    def _write(self, rec: dict[str, Any]) -> None:
        self._records.append(rec)
        self._fh.write(json.dumps(rec) + "\n")

    def on_frame(self, frame: DecodedFrame) -> None:
        rec: dict[str, Any] = {
            "t_ms": self._event_log._clock.now_ms(),
            "seq": len(self._records),
            "kind": "frame",
            "sender": self._name(frame.src),
            "receiver": self._name(frame.dst),
            "layer": frame.layer.value,
            "encrypted": frame.encrypted,
            "decrypted_by_attacker": frame.encrypted,  # Mode 0: attacker holds keys
        }
        if frame.handle is not None:
            rec["handle"] = frame.handle
        if frame.opcode is not None:
            rec["opcode"] = frame.opcode
        if frame.payload:
            rec["payload_hex"] = frame.payload.hex()
        self._write(rec)

    def close(self) -> None:
        self._fh.close()
