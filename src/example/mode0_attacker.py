"""Three attacker capabilities in Mode 0.

Section 1 — passive tap: count every ACL frame seen before pairing.
Section 2 — active drop: drop unencrypted ACL frames, then connect.
Section 3 — threat model: rewrite_frame on an encrypted pair raises ThreatModelViolation.
"""
from __future__ import annotations

import asyncio
import tempfile
from dataclasses import replace
from pathlib import Path

from bth.link.decoders import DecodedFrame, FrameLayer
from bth.link.exceptions import ThreatModelViolation
from bth.link.predicates import acl, encrypted
from bth.scenarios.defaults import build_default_testbed

PERIPHERAL = "F0:F0:F0:F0:F0:01"
LAPTOP1 = "F0:F0:F0:F0:F0:10"


async def section1_passive_tap(work_dir: Path) -> None:
    tb = await build_default_testbed(work_dir=work_dir / "s1")

    seen: list[DecodedFrame] = []
    tb.link.tap(acl(), seen.append)

    await tb.pair_all()
    await tb.connect(tb.laptop1, tb.phone)

    print(f"Section 1 — frames tapped during pair+connect: {len(seen)}")

    await tb.shutdown()


async def section2_active_drop(work_dir: Path) -> None:
    tb = await build_default_testbed(work_dir=work_dir / "s2")

    # Drop before connect so the rule is in place when connection frames flow.
    tb.link.drop(acl() & encrypted(False))

    await tb.pair_all()
    await tb.connect(tb.laptop1)

    snap = tb.link.snapshot()
    print(f"Section 2 — active rules: {snap['rules']}")
    print("Section 2 — unencrypted ACL frames were dropped before delivery.")

    await tb.shutdown()


async def section3_threat_model(work_dir: Path) -> None:
    tb = await build_default_testbed(work_dir=work_dir / "s3")

    await tb.pair_all()

    # pair_all calls on_pairing_complete + on_encryption_enabled for every pair,
    # so the laptop1-peripheral link is ENCRYPTED_AUTHENTICATED at this point.
    synthetic = DecodedFrame(
        layer=FrameLayer.HCI_ACL,
        src=LAPTOP1,
        dst=PERIPHERAL,
        encrypted=True,
        authenticated=True,
        raw=b"\x01\x00\x04\x00\xde\xad\xbe\xef",
    )

    try:
        tb.link.rewrite_frame(synthetic, mutator=lambda f: replace(f, raw=b"\xff" * 8))
        print("Section 3 — rewrite succeeded (unexpected).")
    except ThreatModelViolation as exc:
        print(f"Section 3 — ThreatModelViolation raised as expected: {exc}")

    await tb.shutdown()


async def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        await section1_passive_tap(base)
        await section2_active_drop(base)
        await section3_threat_model(base)


if __name__ == "__main__":
    asyncio.run(main())
