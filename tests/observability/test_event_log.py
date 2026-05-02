import json

import pytest

from bth.observability.clock import FakeClock
from bth.observability.event_log import EventLog


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def log(clock, tmp_path):
    return EventLog(path=tmp_path / "events.jsonl", clock=clock)


def test_emit_writes_jsonl_with_timestamp(log, clock):
    clock.advance(50)
    log.emit("pairing.start", node="laptop1", peer="peripheral")
    log.flush()
    lines = log.path.read_text().strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["t_ms"] == 50
    assert rec["seq"] == 0
    assert rec["kind"] == "pairing.start"
    assert rec["node"] == "laptop1"
    assert rec["peer"] == "peripheral"


def test_seq_monotonic(log):
    log.emit("a")
    log.emit("b")
    log.emit("c")
    log.flush()
    seqs = [json.loads(line)["seq"] for line in log.path.read_text().strip().splitlines()]
    assert seqs == [0, 1, 2]


def test_query_by_kind(log):
    log.emit("pairing.start")
    log.emit("encryption.enabled")
    log.emit("pairing.complete")
    matches = log.query(kind_prefix="pairing.")
    assert [m["kind"] for m in matches] == ["pairing.start", "pairing.complete"]


def test_no_threat_violations_helper_passes_when_clean(log):
    log.emit("pairing.start")
    assert log.no_threat_violations() is True


def test_no_threat_violations_helper_fails_on_violation(log):
    log.emit("threat_model.violation", primitive="forge", level="encrypted_authenticated")
    assert log.no_threat_violations() is False
