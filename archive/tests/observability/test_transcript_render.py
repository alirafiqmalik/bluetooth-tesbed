import json
from pathlib import Path

from bth.observability.transcript_render import render_transcript


def _write_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n")


def test_render_basic_frames_and_crypto(tmp_path: Path) -> None:
    src = tmp_path / "transcript.jsonl"
    _write_jsonl(src, [
        {"t_ms": 0, "seq": 0, "kind": "scenario.connection.decision",
         "central": "linux", "decision": "accept"},
        {"t_ms": 12, "seq": 1, "kind": "frame", "sender": "linux",
         "receiver": "headphone", "layer": "hci_acl",
         "encrypted": False, "decrypted_by_attacker": False,
         "payload_hex": "0102"},
        {"t_ms": 88, "seq": 2, "kind": "crypto.pairing_complete",
         "parties": ["headphone", "linux"],
         "produces": "LK_headphone<->linux"},
        {"t_ms": 92, "seq": 3, "kind": "crypto.encryption_enabled",
         "parties": ["headphone", "linux"],
         "key_ref": "LK_headphone<->linux"},
        {"t_ms": 120, "seq": 4, "kind": "frame", "sender": "linux",
         "receiver": "headphone", "layer": "l2cap",
         "encrypted": True, "decrypted_by_attacker": True,
         "payload_hex": "deadbeef"},
    ])

    out = tmp_path / "transcript.txt"
    render_transcript(src, out, run_id="2026-05-08T14-23-05")
    text = out.read_text()

    assert "# Bluetooth attacker transcript — run 2026-05-08T14-23-05" in text
    assert "[t=   0ms #000]" in text
    assert "scenario.connection.decision" in text
    assert "linux" in text and "headphone" in text
    assert "──▶" in text
    assert "PAIRING_COMPLETE" in text or "pairing_complete" in text
    assert "LK_headphone<->linux" in text
    assert "🔓decrypted" in text
    assert "ENC{" in text


def test_render_summary(tmp_path: Path) -> None:
    src = tmp_path / "transcript.jsonl"
    _write_jsonl(src, [
        {"t_ms": 0, "seq": 0, "kind": "frame", "sender": "linux",
         "receiver": "headphone", "layer": "hci_acl",
         "encrypted": False, "decrypted_by_attacker": False},
        {"t_ms": 50, "seq": 1, "kind": "crypto.pairing_complete",
         "parties": ["headphone", "linux"], "produces": "LK_headphone<->linux"},
        {"t_ms": 60, "seq": 2, "kind": "crypto.encryption_enabled",
         "parties": ["headphone", "linux"], "key_ref": "LK_headphone<->linux"},
        {"t_ms": 70, "seq": 3, "kind": "frame", "sender": "headphone",
         "receiver": "linux", "layer": "l2cap",
         "encrypted": True, "decrypted_by_attacker": True},
    ])

    from bth.observability.transcript_render import render_summary
    out = tmp_path / "summary.txt"
    render_summary(src, out, run_id="run-1")
    text = out.read_text()

    assert "run-1" in text
    assert "frames: 2" in text
    assert "pairings: 1" in text
    assert "encryption upgrades: 1" in text
    assert "threat violations: 0" in text
    assert "LK_headphone<->linux" in text
