import json
from pathlib import Path

from bth.link.decoders import DecodedFrame, FrameLayer
from bth.observability.clock import FakeClock
from bth.observability.event_log import EventLog
from bth.observability.transcript import TranscriptRecorder


def _link_stub():
    class _Link:
        def __init__(self) -> None:
            self.callback = None
        def tap(self, predicate, callback):
            self.callback = callback
    return _Link()


def test_on_frame_writes_jsonl_record(tmp_path: Path) -> None:
    work_dir = tmp_path
    clock = FakeClock()
    event_log = EventLog(path=work_dir / "events.jsonl", clock=clock)
    link = _link_stub()
    name_by_addr = {
        "F0:F0:F0:F0:F0:01": "headphone",
        "F0:F0:F0:F0:F0:10": "linux",
    }
    rec = TranscriptRecorder(work_dir, link, event_log, name_by_addr)

    frame = DecodedFrame(
        layer=FrameLayer.HCI_ACL,
        src="F0:F0:F0:F0:F0:10",
        dst="F0:F0:F0:F0:F0:01",
        encrypted=True, authenticated=True,
        raw=b"\x01\x00\x05\x00hello",
        handle=0x01, payload=b"hello",
    )
    rec.on_frame(frame)
    rec.close()

    lines = (work_dir / "transcript.jsonl").read_text().splitlines()
    # encrypted frame emits a crypto.encryption_enabled synth record first
    assert len(lines) == 2
    enc = json.loads(lines[0])
    assert enc["kind"] == "crypto.encryption_enabled"
    assert sorted(enc["parties"]) == ["headphone", "linux"]
    obj = json.loads(lines[1])
    assert obj["kind"] == "frame"
    assert obj["sender"] == "linux"
    assert obj["receiver"] == "headphone"
    assert obj["layer"] == "hci_acl"
    assert obj["encrypted"] is True
    assert obj["decrypted_by_attacker"] is True
    assert obj["payload_hex"] == "68656c6c6f"


def test_unknown_addr_falls_back_to_address(tmp_path: Path) -> None:
    work_dir = tmp_path
    event_log = EventLog(path=work_dir / "events.jsonl", clock=FakeClock())
    rec = TranscriptRecorder(work_dir, _link_stub(), event_log, {})
    frame = DecodedFrame(
        layer=FrameLayer.LMP, src="AA:BB:CC:DD:EE:FF", dst="11:22:33:44:55:66",
        encrypted=False, authenticated=False, raw=b"\x01",
    )
    rec.on_frame(frame)
    rec.close()
    obj = json.loads((work_dir / "transcript.jsonl").read_text().splitlines()[0])
    assert obj["sender"] == "AA:BB:CC:DD:EE:FF"
    assert obj["receiver"] == "11:22:33:44:55:66"


def test_pairing_complete_event_recorded(tmp_path: Path) -> None:
    work_dir = tmp_path
    event_log = EventLog(path=work_dir / "events.jsonl", clock=FakeClock())
    rec = TranscriptRecorder(work_dir, _link_stub(), event_log, {})
    event_log.subscribe(rec.on_event)

    event_log.emit("pairing.complete", peripheral="headphone", central="linux")
    rec.close()

    objs = [json.loads(l) for l in (work_dir / "transcript.jsonl").read_text().splitlines()]
    crypto = [o for o in objs if o["kind"] == "crypto.pairing_complete"]
    assert len(crypto) == 1
    assert crypto[0]["parties"] == ["headphone", "linux"]
    assert crypto[0]["produces"] == "LK_headphone<->linux"


def test_first_encrypted_frame_synthesises_encryption_enabled(tmp_path: Path) -> None:
    work_dir = tmp_path
    event_log = EventLog(path=work_dir / "events.jsonl", clock=FakeClock())
    rec = TranscriptRecorder(work_dir, _link_stub(), event_log,
                             {"AA:01": "linux", "AA:02": "headphone"})
    f = DecodedFrame(layer=FrameLayer.HCI_ACL, src="AA:01", dst="AA:02",
                     encrypted=True, authenticated=True, raw=b"")
    rec.on_frame(f)
    rec.on_frame(f)  # second encrypted frame on same pair: no new synth event
    rec.close()

    objs = [json.loads(l) for l in (work_dir / "transcript.jsonl").read_text().splitlines()]
    enc = [o for o in objs if o["kind"] == "crypto.encryption_enabled"]
    assert len(enc) == 1
    assert sorted(enc[0]["parties"]) == ["headphone", "linux"]


def test_threat_violation_event_recorded(tmp_path: Path) -> None:
    work_dir = tmp_path
    event_log = EventLog(path=work_dir / "events.jsonl", clock=FakeClock())
    rec = TranscriptRecorder(work_dir, _link_stub(), event_log, {})
    event_log.subscribe(rec.on_event)

    event_log.emit("threat_model.violation", reason="rewrite of encrypted frame")
    rec.close()

    objs = [json.loads(l) for l in (work_dir / "transcript.jsonl").read_text().splitlines()]
    viol = [o for o in objs if o["kind"] == "crypto.threat_violation"]
    assert len(viol) == 1
    assert viol[0]["reason"] == "rewrite of encrypted frame"


def test_scenario_event_recorded(tmp_path: Path) -> None:
    work_dir = tmp_path
    event_log = EventLog(path=work_dir / "events.jsonl", clock=FakeClock())
    rec = TranscriptRecorder(work_dir, _link_stub(), event_log, {})
    event_log.subscribe(rec.on_event)

    event_log.emit("connection.decision", central="linux", decision="accept")
    rec.close()

    objs = [json.loads(l) for l in (work_dir / "transcript.jsonl").read_text().splitlines()]
    scen = [o for o in objs if o["kind"] == "scenario.connection.decision"]
    assert len(scen) == 1
    assert scen[0]["central"] == "linux"


def test_close_renders_text_artifacts(tmp_path: Path) -> None:
    work_dir = tmp_path
    event_log = EventLog(path=work_dir / "events.jsonl", clock=FakeClock())
    rec = TranscriptRecorder(work_dir, _link_stub(), event_log,
                             {"AA:01": "linux", "AA:02": "headphone"})
    f = DecodedFrame(layer=FrameLayer.HCI_ACL, src="AA:01", dst="AA:02",
                     encrypted=False, authenticated=False, raw=b"\x00")
    rec.on_frame(f)
    rec.close()

    assert (work_dir / "transcript.jsonl").exists()
    assert (work_dir / "transcript.txt").exists()
    assert (work_dir / "summary.txt").exists()
    txt = (work_dir / "transcript.txt").read_text()
    assert "linux" in txt and "headphone" in txt
