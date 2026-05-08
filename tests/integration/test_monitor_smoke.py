"""Smoke test for experiments/monitor.py — runs the script end-to-end and
verifies all output artifacts exist with sensible content.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments"))

import monitor  # noqa: E402


@pytest.mark.asyncio
async def test_monitor_smoke(tmp_path: Path) -> None:
    work_dir = await monitor.main(work_dir=tmp_path / "run")

    for fname in (
        "events.jsonl",
        "transcript.jsonl",
        "transcript.txt",
        "summary.txt",
        "headphone.btsnoop",
        "linux.btsnoop",
        "android.btsnoop",
    ):
        assert (work_dir / fname).exists(), f"missing {fname}"

    summary = (work_dir / "summary.txt").read_text()
    assert "threat violations: 0" in summary
    assert "pairings: 2" in summary  # both centrals paired

    transcript = (work_dir / "transcript.txt").read_text()
    assert "PAIRING_COMPLETE" in transcript
    assert "scenario.connection.decision" in transcript
    assert "scenario.a2dp.start.decision" in transcript
    assert "scenario.hfp.call.decision" in transcript
