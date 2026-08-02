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
from bth.observability.transcript_render import render_summary, render_transcript


class TranscriptRecorder:
    def __init__(
        self,
        work_dir: Path,
        link: Any,
        event_log: EventLog,
        name_by_addr: dict[str, str],
        *,
        run_id: str | None = None,
    ) -> None:
        self._work_dir = Path(work_dir)
        self._work_dir.mkdir(parents=True, exist_ok=True)
        self._event_log = event_log
        self._name_by_addr = dict(name_by_addr)
        self._records: list[dict[str, Any]] = []
        self._fh = (self._work_dir / "transcript.jsonl").open("w", buffering=1)
        self._seen_encrypted_pairs: set[tuple[str, str]] = set()
        self._run_id = run_id or self._work_dir.name
        link.tap(acl(), self.on_frame)

    def _name(self, addr: str) -> str:
        return self._name_by_addr.get(addr, addr)

    def _write(self, rec: dict[str, Any]) -> None:
        self._records.append(rec)
        self._fh.write(json.dumps(rec) + "\n")

    def on_frame(self, frame: DecodedFrame) -> None:
        if frame.encrypted:
            pair = (self._name(frame.src), self._name(frame.dst))
            canonical = tuple(sorted(pair))
            if canonical not in self._seen_encrypted_pairs:
                self._seen_encrypted_pairs.add(canonical)
                self._write({
                    "t_ms": self._event_log._clock.now_ms(),
                    "seq": len(self._records),
                    "kind": "crypto.encryption_enabled",
                    "parties": list(canonical),
                    "key_ref": f"LK_{canonical[0]}<->{canonical[1]}",
                })
        rec: dict[str, Any] = {
            "t_ms": self._event_log._clock.now_ms(),
            "seq": len(self._records),
            "kind": "frame",
            "sender": self._name(frame.src),
            "receiver": self._name(frame.dst),
            "layer": frame.layer.value,
            "encrypted": frame.encrypted,
            "decrypted_by_attacker": frame.encrypted,
        }
        if frame.handle is not None:
            rec["handle"] = frame.handle
        if frame.opcode is not None:
            rec["opcode"] = frame.opcode
        if frame.payload:
            rec["payload_hex"] = frame.payload.hex()
        self._write(rec)

    def on_event(self, record: dict[str, Any]) -> None:
        kind = record.get("kind", "")
        out: dict[str, Any] = {
            "t_ms": record.get("t_ms", 0),
            "seq": len(self._records),
        }
        if kind == "pairing.complete":
            parties = sorted([record.get("peripheral", "?"), record.get("central", "?")])
            out["kind"] = "crypto.pairing_complete"
            out["parties"] = parties
            out["produces"] = f"LK_{parties[0]}<->{parties[1]}"
        elif kind == "threat_model.violation":
            out["kind"] = "crypto.threat_violation"
            for k, v in record.items():
                if k not in ("t_ms", "seq", "kind"):
                    out[k] = v
        elif kind == "attacker.primitive":
            out["kind"] = "crypto.primitive"
            for k, v in record.items():
                if k not in ("t_ms", "seq", "kind"):
                    out[k] = v
        elif kind.startswith(("connection.", "a2dp.", "hfp.", "peripheral.")):
            out["kind"] = f"scenario.{kind}"
            for k, v in record.items():
                if k not in ("t_ms", "seq", "kind"):
                    out[k] = v
        else:
            return  # ignore unknown / internal kinds
        self._write(out)

    def close(self) -> None:
        self._fh.close()
        src = self._work_dir / "transcript.jsonl"
        render_transcript(src, self._work_dir / "transcript.txt", run_id=self._run_id)
        render_summary(src, self._work_dir / "summary.txt", run_id=self._run_id)
