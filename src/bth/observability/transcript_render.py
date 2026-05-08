"""Render transcript.jsonl into a human-readable transcript.txt."""
from __future__ import annotations

import json
from pathlib import Path


def _line_prefix(t_ms: int, seq: int) -> str:
    return f"[t={t_ms:>4}ms #{seq:03d}]"


def _frame_line(rec: dict) -> str:
    sender = rec["sender"]
    receiver = rec["receiver"]
    layer = rec["layer"].upper()
    enc = rec.get("encrypted", False)
    dec = rec.get("decrypted_by_attacker", False)
    payload = rec.get("payload_hex", "")
    if enc:
        body = f"{layer} ENC{{ {payload} }}"
        if dec:
            body += " 🔓decrypted"
    else:
        body = f"{layer} {payload}".rstrip()
    return f"{sender:<9} ──▶ {receiver:<9} {body}"


def _crypto_line(rec: dict) -> str:
    kind = rec["kind"].split(".", 1)[1].upper()
    parties = rec.get("parties", [])
    extra = ""
    if "produces" in rec:
        extra = f"  ⇒ {rec['produces']}"
    elif "key_ref" in rec:
        extra = f"  [{rec['key_ref']}]"
    return f"*  {kind}  parties={parties}{extra}"


def _scenario_line(rec: dict) -> str:
    fields = {k: v for k, v in rec.items() if k not in ("t_ms", "seq", "kind")}
    return f"*  {rec['kind']}  {fields}"


def render_transcript(src: Path, dst: Path, *, run_id: str) -> None:
    lines: list[str] = [
        f"# Bluetooth attacker transcript — run {run_id}",
        "",
    ]
    for raw in Path(src).read_text().splitlines():
        if not raw.strip():
            continue
        rec = json.loads(raw)
        prefix = _line_prefix(rec["t_ms"], rec["seq"])
        kind = rec["kind"]
        if kind == "frame":
            body = _frame_line(rec)
        elif kind.startswith("crypto."):
            body = _crypto_line(rec)
        else:
            body = _scenario_line(rec)
        lines.append(f"{prefix}  {body}")
    Path(dst).write_text("\n".join(lines) + "\n")


def render_summary(src: Path, dst: Path, *, run_id: str) -> None:
    frames = 0
    by_sender: dict[str, int] = {}
    pairings: list[list[str]] = []
    keys: set[str] = set()
    encryption_upgrades = 0
    violations: list[dict] = []

    for raw in Path(src).read_text().splitlines():
        if not raw.strip():
            continue
        rec = json.loads(raw)
        kind = rec["kind"]
        if kind == "frame":
            frames += 1
            by_sender[rec["sender"]] = by_sender.get(rec["sender"], 0) + 1
        elif kind == "crypto.pairing_complete":
            pairings.append(rec.get("parties", []))
            if "produces" in rec:
                keys.add(rec["produces"])
        elif kind == "crypto.encryption_enabled":
            encryption_upgrades += 1
            if "key_ref" in rec:
                keys.add(rec["key_ref"])
        elif kind == "crypto.threat_violation":
            violations.append(rec)

    lines = [
        f"# Run summary — {run_id}",
        "",
        f"frames: {frames}",
        f"  by sender: {by_sender}",
        f"pairings: {len(pairings)}",
    ]
    for p in pairings:
        lines.append(f"  - {p}")
    lines += [
        f"encryption upgrades: {encryption_upgrades}",
        f"established keys ({len(keys)}):",
    ]
    for k in sorted(keys):
        lines.append(f"  - {k}")
    lines.append(f"threat violations: {len(violations)}")
    for v in violations:
        lines.append(f"  - {v}")
    Path(dst).write_text("\n".join(lines) + "\n")
