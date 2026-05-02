"""Acceptance: a scenario with no attacker rules runs cleanly.

Spec §13.2 — the AttackerLink exposes all primitives in §8 with threat-model
enforcement, and a scenario with no attack process produces a clean baseline
with zero threat-model violations.
"""
import pytest


@pytest.mark.asyncio
async def test_baseline_no_attack_clean_event_log(testbed):
    await testbed.pair_all()
    await testbed.connect(testbed.laptop1, testbed.phone)
    await testbed.a2dp_start(testbed.laptop1)
    await testbed.a2dp_start(testbed.phone)
    await testbed.hfp_call(testbed.phone, direction="incoming")

    testbed.event_log.flush()
    assert testbed.event_log.no_threat_violations()


@pytest.mark.asyncio
async def test_baseline_btsnoop_files_created(testbed, tmp_path):
    await testbed.pair_all()
    await testbed.shutdown()
    for name in ("peripheral", "laptop1", "phone", "phone2"):
        path = testbed.work_dir / f"{name}.btsnoop"
        assert path.exists()
        assert path.stat().st_size >= 16
