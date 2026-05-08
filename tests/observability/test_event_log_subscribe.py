from pathlib import Path

from bth.observability.clock import FakeClock
from bth.observability.event_log import EventLog


def test_subscribe_receives_records(tmp_path: Path) -> None:
    log = EventLog(path=tmp_path / "events.jsonl", clock=FakeClock())
    seen: list[dict] = []
    log.subscribe(seen.append)

    log.emit("pairing.complete", peripheral="headphone", central="linux")
    log.emit("connection.decision", central="linux", decision="accept")

    assert len(seen) == 2
    assert seen[0]["kind"] == "pairing.complete"
    assert seen[0]["central"] == "linux"
    assert seen[1]["kind"] == "connection.decision"
    assert seen[0]["seq"] == 0
    assert seen[1]["seq"] == 1
    log.close()


def test_subscribe_does_not_break_existing_query(tmp_path: Path) -> None:
    log = EventLog(path=tmp_path / "events.jsonl", clock=FakeClock())
    log.subscribe(lambda r: None)
    log.emit("pairing.complete", peripheral="headphone", central="linux")

    matches = list(log.query(kind="pairing.complete"))
    assert len(matches) == 1
    log.close()
