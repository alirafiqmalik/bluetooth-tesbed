"""Simplest useful Mode 0 workflow.

Four nodes, all virtual. Pair, connect, stream A2DP, inspect the event log.
"""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from bth.scenarios.defaults import build_default_testbed


async def main() -> None:
    print(tempfile.TemporaryDirectory())
    with tempfile.TemporaryDirectory() as tmp:
        work_dir = Path(tmp)
        tb = await build_default_testbed(work_dir=work_dir)

        await tb.pair_all()
        await tb.connect(tb.laptop1, tb.phone)
        await tb.a2dp_start(tb.laptop1)

        tb.event_log.flush()

        lines = (work_dir / "events.jsonl").read_text().splitlines()
        kinds = sorted({json.loads(ln)["kind"] for ln in lines if ln})
        print("Event kinds recorded:", kinds)

        await tb.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
