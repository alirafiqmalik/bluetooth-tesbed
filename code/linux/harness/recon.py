#!/usr/bin/env python3
"""Passive+active BLE/BR-EDR discovery over the local BlueZ adapter.

Usage:
    python3 recon.py [--seconds 20] [--adapter hci0] [--json out.json]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys

from dbus_next.errors import DBusError

import blue_dbus


async def scan(adapter_name: str, seconds: float) -> list[dict]:
    bus = await blue_dbus.get_bus()
    adapter_path = await blue_dbus.find_adapter_path(bus, adapter_name)
    adapter = await blue_dbus.get_interface(
        bus, blue_dbus.BLUEZ_SERVICE, adapter_path, blue_dbus.ADAPTER_IFACE
    )

    await adapter.call_start_discovery()
    await asyncio.sleep(seconds)
    try:
        await adapter.call_stop_discovery()
    except DBusError:
        pass  # already stopped, e.g. adapter timed out discovery itself

    objects = await blue_dbus.get_managed_objects(bus)
    results = []
    for path, ifaces in objects.items():
        raw_dev = ifaces.get(blue_dbus.DEVICE_IFACE)
        if raw_dev is None or f"/{adapter_name}/" not in path:
            continue
        dev = blue_dbus.unwrap(raw_dev)
        results.append(
            {
                "address": dev.get("Address", ""),
                "address_type": dev.get("AddressType", ""),
                "name": dev.get("Name") or None,
                "alias": dev.get("Alias") or None,
                "rssi": dev.get("RSSI"),
                "class": hex(dev["Class"]) if "Class" in dev else None,
                "icon": dev.get("Icon") or None,
                "paired": bool(dev.get("Paired", False)),
                "bonded": bool(dev.get("Bonded", False)),
                "connected": bool(dev.get("Connected", False)),
                "uuids": dev.get("UUIDs", []),
                "legacy_pairing": dev.get("LegacyPairing"),
            }
        )
    results.sort(key=lambda d: (d["rssi"] is None, -(d["rssi"] or -999)))
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--adapter", default="hci0")
    ap.add_argument("--seconds", type=float, default=20.0)
    ap.add_argument("--json", type=str, help="write full JSON results here")
    args = ap.parse_args(argv)

    results = asyncio.run(scan(args.adapter, args.seconds))

    for d in results:
        label = d["name"] or d["alias"] or "(no name)"
        rssi = f"{d['rssi']:>4} dBm" if d["rssi"] is not None else "  n/a  "
        flags = "".join(
            [
                "P" if d["paired"] else "-",
                "B" if d["bonded"] else "-",
                "C" if d["connected"] else "-",
            ]
        )
        print(f"{d['address']}  {rssi}  [{flags}]  {label}")

    if args.json:
        with open(args.json, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nwrote {len(results)} devices to {args.json}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
