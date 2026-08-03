#!/usr/bin/env python3
"""Daily-use lock: tells every harness script in this directory to leave a device alone.

The XM4 (and any other registered device) is real daily-use hardware, not just a lab target.
When this lock is held for a device's address, `keepalive_monitor.py`, `a2dp_source.py`, and
`multipoint_probe.py` all refuse to connect to it, and `lock` itself disconnects it immediately
if this host is currently connected.

Lock state lives outside any session-specific scratch dir (`/tmp/bt_harness_locks/`) so it
persists across Claude sessions on this machine and is trivial to inspect/clear by hand if
needed -- `rm -rf /tmp/bt_harness_locks/` clears everything.

Usage:
    python3 daily_use_lock.py lock AC:80:0A:2E:43:60      # disconnect now, block reconnects
    python3 daily_use_lock.py unlock AC:80:0A:2E:43:60    # allow the harness to use it again
    python3 daily_use_lock.py status AC:80:0A:2E:43:60
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

LOCK_DIR = Path("/tmp/bt_harness_locks")


def _lock_path(address: str) -> Path:
    return LOCK_DIR / address.upper().replace(":", "_")


def is_locked(address: str) -> bool:
    """Import and call this from other harness scripts before connecting to `address`."""
    return _lock_path(address).exists()


def lock(address: str) -> None:
    """Two layers, deliberately: the lock file makes every harness script (keepalive_monitor.py,
    a2dp_source.py, multipoint_probe.py) refuse to even attempt a connection -- but that only
    protects against scripts that remember to check it. bluetoothctl block additionally makes
    bluetoothd itself reject any connection attempt at the adapter level, a real guarantee that
    doesn't depend on any script's cooperation. Both together, not either alone."""
    LOCK_DIR.mkdir(parents=True, exist_ok=True)
    _lock_path(address).write_text(f"locked at {time.time()}\n")
    subprocess.run(["bluetoothctl", "disconnect", address], capture_output=True, text=True)
    block_result = subprocess.run(["bluetoothctl", "block", address], capture_output=True, text=True)
    print(f"locked {address}: disconnected, harness scripts will refuse to connect, and bluetoothd will reject any connection attempt until unlocked", file=sys.stderr)
    print(block_result.stdout, file=sys.stderr)


def unlock(address: str) -> None:
    path = _lock_path(address)
    if path.exists():
        path.unlink()
    unblock_result = subprocess.run(["bluetoothctl", "unblock", address], capture_output=True, text=True)
    print(f"unlocked {address}: harness scripts may connect again, and bluetoothd will accept connections again", file=sys.stderr)
    print(unblock_result.stdout, file=sys.stderr)


def status(address: str) -> None:
    print("LOCKED" if is_locked(address) else "unlocked")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("lock", "unlock", "status"):
        p = sub.add_parser(name)
        p.add_argument("address")
    args = ap.parse_args(argv)

    {"lock": lock, "unlock": unlock, "status": status}[args.cmd](args.address)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
