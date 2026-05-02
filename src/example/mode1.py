"""Mode 1 example: multiple virtual centrals connecting to a mock peripheral."""
from __future__ import annotations

import asyncio
import collections
import json
import shutil
import tempfile
from pathlib import Path

from bth.bridge.mode1 import build_mode1_testbed
from bth.bridge.transport import TransportSpec

_CENTRAL_TRANSPORTS = {
    "laptop1": TransportSpec.mock(),
    "phone": TransportSpec.mock(),
    "phone2": TransportSpec.mock(),
}
_PERIPHERAL_ADDRESS = "F0:F0:F0:F0:F0:01"


def _print_summary(work_dir: Path) -> None:
    btsnoop_count = sum(1 for _ in work_dir.glob("*.btsnoop"))
    print(f"btsnoop captures written: {btsnoop_count}")

    kind_counts: dict[str, int] = collections.Counter(
        json.loads(line)["kind"]
        for line in (work_dir / "events.jsonl").read_text().splitlines()
        if line.strip()
    )
    for kind, count in sorted(kind_counts.items()):
        print(f"  {kind}: {count}")


async def main() -> None:
    work_dir = Path(tempfile.mkdtemp(prefix="bth-mode1-"))
    try:
        tb = await build_mode1_testbed(
            peripheral_address=_PERIPHERAL_ADDRESS,
            central_transports=_CENTRAL_TRANSPORTS,
            work_dir=work_dir,
        )
        await tb.connect_all()
        tb.event_log.flush()
        await tb.shutdown()
        _print_summary(work_dir)
    finally:
        shutil.rmtree(work_dir)


# On a real bench, swap mock transports for USB addresses and set the actual
# headphone BD_ADDR:
#
#   central_transports={
#       "laptop1": TransportSpec.from_string("usb:0"),
#       "phone":   TransportSpec.from_string("usb:1"),
#       "phone2":  TransportSpec.from_string("usb:2"),
#   },
#   peripheral_address="AA:BB:CC:DD:EE:FF",


if __name__ == "__main__":
    asyncio.run(main())
