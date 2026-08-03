"""The fixed dispatch table (design §9): the only harness actions EXECUTE may ever call.

Every entry wraps an existing, already-hardware-validated research_bot/harness function -- no
shell evaluation, no free-form action names reaching real code. Adding a capability means adding
an entry here, not passing arbitrary strings through to a harness module.

research_bot/harness's own modules (multipoint_probe.py etc.) pull in dbus_next, which most of
the pipeline (state-machine mechanics, corpus/model bookkeeping) has no business depending on --
so those harness modules are imported lazily, inside each wrapper, not at module load time.
"""
from __future__ import annotations

import sys

from .campaign import REPO_ROOT

HARNESS_DIR = REPO_ROOT / "research_bot" / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))  # a one-time, process-lifetime mutation -- not repeated per call

import daily_use_lock  # noqa: E402  (lightweight: no dbus_next dependency, safe to import eagerly)


async def _connect(*, device_address: str, adapter: str = "hci0", **_ignored) -> str:
    import multipoint_probe
    await multipoint_probe.connect(device_address, adapter)
    return "connected"


def _make_trigger(verb: str):
    async def _trigger(**_ignored) -> str:
        import multipoint_probe
        await multipoint_probe.trigger(verb)
        return f"{verb}d"
    return _trigger


ALLOWED_ACTIONS = {
    "connect": _connect,
    "trigger_pause": _make_trigger("pause"),
    "trigger_resume": _make_trigger("resume"),
}
