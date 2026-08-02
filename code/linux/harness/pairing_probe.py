#!/usr/bin/env python3
"""Pair with a target device and report the real negotiated security parameters.

This formalizes the manual procedure used against the Sony WH-1000XM4
earlier in this research: remove any stale bond (so the pairing is fresh,
not cached), pair with our own KeyboardDisplay-capability agent registered
(so we present the *best* IO capability we can, and the negotiated result
reflects the target's own capability rather than a downgrade on our side),
then parse the live btmon capture for what was actually exchanged.

btmon needs root and is expected to already be running against the target
snoop file (see README) -- this script does not escalate privileges itself.

Usage:
    python3 pairing_probe.py AC:80:0A:2E:43:60 \
        --snoop-file /path/to/linux_session.snoop \
        --json out.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

from dbus_next.errors import DBusError

import blue_dbus
import btmon_parse


async def ensure_device_known(bus, adapter, adapter_name: str, address: str, scan_seconds: float) -> str:
    path = await blue_dbus.find_device_path(bus, address, adapter_name)
    if path:
        return path
    print(f"{address} not yet known to bluetoothd; scanning for {scan_seconds:.0f}s...", file=sys.stderr)
    await adapter.call_start_discovery()
    deadline = time.monotonic() + scan_seconds
    while time.monotonic() < deadline:
        await asyncio.sleep(1)
        path = await blue_dbus.find_device_path(bus, address, adapter_name)
        if path:
            break
    try:
        await adapter.call_stop_discovery()
    except DBusError:
        pass
    if not path:
        raise RuntimeError(
            f"{address} did not appear during discovery -- is it powered on and "
            "in pairing/discoverable mode, and in range of this adapter?"
        )
    return path


async def probe(
    address: str,
    adapter_name: str,
    fresh: bool,
    capability: str,
    scan_seconds: float,
    pair_timeout: float,
) -> dict:
    bus = await blue_dbus.get_bus()
    adapter_path = await blue_dbus.find_adapter_path(bus, adapter_name)
    adapter = await blue_dbus.get_interface(
        bus, blue_dbus.BLUEZ_SERVICE, adapter_path, blue_dbus.ADAPTER_IFACE
    )

    agent = await blue_dbus.register_agent(bus, capability=capability)

    device_path = await ensure_device_known(bus, adapter, adapter_name, address, scan_seconds)

    if fresh:
        props = await blue_dbus.device_props(bus, device_path)
        if props.get("Paired") or props.get("Bonded"):
            print(f"removing existing bond for {address} to force a fresh pairing", file=sys.stderr)
            await adapter.call_remove_device(device_path)
            device_path = await ensure_device_known(bus, adapter, adapter_name, address, scan_seconds)

    device = await blue_dbus.get_interface(bus, blue_dbus.BLUEZ_SERVICE, device_path, blue_dbus.DEVICE_IFACE)

    pair_started_at = time.time()
    pair_error: str | None = None
    try:
        await asyncio.wait_for(device.call_pair(), timeout=pair_timeout)
    except asyncio.TimeoutError:
        pair_error = f"pairing did not complete within {pair_timeout:.0f}s"
    except DBusError as exc:
        pair_error = f"{exc.type}: {exc.text}" if hasattr(exc, "type") else str(exc)

    final_props = await blue_dbus.device_props(bus, device_path)

    return {
        "address": address.upper(),
        "adapter": adapter_name,
        "pair_started_at": pair_started_at,
        "pair_error": pair_error,
        "paired": bool(final_props.get("Paired", False)),
        "bonded": bool(final_props.get("Bonded", False)),
        "name": final_props.get("Name") or final_props.get("Alias"),
        "agent_events": agent.events,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("address", help="target BD_ADDR, e.g. AC:80:0A:2E:43:60")
    ap.add_argument("--adapter", default="hci0")
    ap.add_argument("--snoop-file", required=True, help="path btmon -w is already writing to (needs root)")
    ap.add_argument(
        "--capability",
        default="KeyboardDisplay",
        choices=["DisplayOnly", "DisplayYesNo", "KeyboardOnly", "NoInputNoOutput", "KeyboardDisplay"],
        help="IO capability we present -- KeyboardDisplay is the most capable common choice, "
        "so the negotiated result reflects the target's own capability rather than a "
        "downgrade caused by our side",
    )
    ap.add_argument("--no-fresh", action="store_true", help="don't remove an existing bond first")
    ap.add_argument("--scan-seconds", type=float, default=15.0)
    ap.add_argument("--pair-timeout", type=float, default=20.0)
    ap.add_argument("--json", type=str, help="write full JSON report here")
    args = ap.parse_args(argv)

    snoop_path = Path(args.snoop_file)
    if not snoop_path.exists():
        ap.error(
            f"{snoop_path} does not exist -- start btmon first, e.g.:\n"
            f"  sudo btmon -w {snoop_path}"
        )

    result = asyncio.run(
        probe(
            args.address,
            args.adapter,
            fresh=not args.no_fresh,
            capability=args.capability,
            scan_seconds=args.scan_seconds,
            pair_timeout=args.pair_timeout,
        )
    )

    try:
        record = btmon_parse.probe_address(str(snoop_path), args.address)
        result["security"] = record.to_dict()
    except subprocess.CalledProcessError as exc:
        result["security"] = None
        result["security_parse_error"] = f"btmon -r failed (permissions? file readable?): {exc}"

    print(json.dumps(result, indent=2))

    if args.json:
        with open(args.json, "w") as f:
            json.dump(result, f, indent=2)
        print(f"\nwrote report to {args.json}", file=sys.stderr)

    return 0 if result.get("paired") else 1


if __name__ == "__main__":
    raise SystemExit(main())
