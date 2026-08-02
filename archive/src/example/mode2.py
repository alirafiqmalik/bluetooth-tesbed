"""Mode 2 example: virtual peripheral on a mock RF medium, benign mock central."""
from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
from pathlib import Path

from bth.bridge.mode2 import build_mode2_testbed
from bth.bridge.transport import TransportSpec


async def main() -> None:
    work_dir = Path(tempfile.mkdtemp(prefix="bth-mode2-"))
    try:
        tb = await build_mode2_testbed(
            peripheral_transport=TransportSpec.mock(),
            work_dir=work_dir,
        )

        async def _log_connection(*args, **kwargs) -> bool:
            print("fault hook fired: on_connection_request")
            # Return False so the connection proceeds normally.
            return False

        tb.register_fault_hook("on_connection_request", _log_connection)

        await tb.connect_mock_central()

        # Yield to the event loop so the fault hook task scheduled by the
        # connection listener has time to run before we flush.
        await asyncio.sleep(0)

        tb.event_log.flush()

        kinds = [
            json.loads(line)["kind"]
            for line in (work_dir / "events.jsonl").read_text().splitlines()
            if line.strip()
        ]
        print("events recorded:", kinds)

        assert "fault_hook.fired" in kinds, f"expected fault_hook.fired in {kinds}"
        print("fault_hook.fired confirmed in events.jsonl")

        await tb.shutdown()
    finally:
        shutil.rmtree(work_dir)

    # On a real bench, swap mock for a USB dongle and wait for a real central to
    # connect over RF instead of calling connect_mock_central():
    #
    #   tb = await build_mode2_testbed(
    #       peripheral_transport=TransportSpec.from_string("usb:0"),
    #       work_dir=Path("runs/mode2"),
    #   )
    #   input("Connect your phone to the peripheral, then press Enter...")
    #   tb.event_log.flush()
    #   await tb.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
