# bth — Bluetooth Classic multipoint testbed

Bumble-based Python testbed for BR/EDR multipoint experiments with a
network-only attacker model. Three modes are supported:

- **Mode 0** — fully virtual (all nodes on a shared bumble `LocalLink`)
- **Mode 1** — real peripheral, virtual centrals via USB dongles
- **Mode 2** — virtual peripheral via USB dongle, real central over RF

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest -v
```

## Hardware bridge modes

**Mode 1 — real peripheral, virtual centrals via USB dongles**

Each central connects to a real Bluetooth headphone via its own USB dongle.
Replace `TransportSpec.mock()` with the actual USB addresses on your machine:

```python
from pathlib import Path
from bth.bridge.mode1 import build_mode1_testbed
from bth.bridge.transport import TransportSpec

tb = await build_mode1_testbed(
    peripheral_address="AA:BB:CC:DD:EE:FF",  # your headphone's BD_ADDR
    central_transports={
        "laptop1": TransportSpec.from_string("usb:0"),
        "phone":   TransportSpec.from_string("usb:1"),
        "phone2":  TransportSpec.from_string("usb:2"),
    },
    work_dir=Path("runs/mode1"),
)
await tb.connect_all()
await tb.shutdown()
```

**Mode 2 — virtual peripheral via USB dongle, real central over RF**

A bumble peripheral advertises on a real dongle; any real central can connect:

```python
from pathlib import Path
from bth.bridge.mode2 import build_mode2_testbed
from bth.bridge.transport import TransportSpec

tb = await build_mode2_testbed(
    peripheral_transport=TransportSpec.from_string("usb:0"),
    work_dir=Path("runs/mode2"),
)
# Wait for real central to connect over RF, then:
await tb.shutdown()
```

Both modes write per-node btsnoop files (loadable in Wireshark) and a
structured JSON-Lines event log to `work_dir/`.

## Spec & plan

- Design: `docs/superpowers/specs/2026-05-01-bluetooth-multipoint-testbed-design.md`
- Plan:   `docs/superpowers/plans/2026-05-01-bluetooth-multipoint-testbed-core.md`

## Writing a scenario

```python
import pytest
from bth.scenarios.defaults import build_default_testbed

@pytest.mark.asyncio
async def test_my_experiment(tmp_path):
    tb = await build_default_testbed(work_dir=tmp_path)
    try:
        await tb.pair_all()
        await tb.connect(tb.laptop1, tb.phone)
        # ... your attack process or observation
    finally:
        await tb.shutdown()
```

