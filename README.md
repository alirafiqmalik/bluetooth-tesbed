# bth — Bluetooth Classic multipoint testbed

Bumble-based Python testbed for BR/EDR multipoint experiments with a
network-only attacker model. Mode 0 (fully virtual) is implemented in this
release; Modes 1 and 2 (hardware bridging) are forthcoming.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest -v
```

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
