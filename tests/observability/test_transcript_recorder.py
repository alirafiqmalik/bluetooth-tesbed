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
    assert len(lines) == 1
    obj = json.loads(lines[0])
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
