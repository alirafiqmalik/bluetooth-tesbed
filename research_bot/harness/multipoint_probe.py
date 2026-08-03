#!/usr/bin/env python3
"""Single-host half of the dual-source multipoint arbitration experiment
(research_bot/gateway/capability-mapping.md's required build item).

Connects this Linux host to an already-paired, registered target as an A2DP source, routes real
audio to it, and triggers a real pause/resume through media_source.py's MPRIS service so that
`mpris-proxy` bridges the change to `org.bluez.MediaPlayer1` -- exercising the actual
AVRCP-Target-side reporting path (EVENT_PLAYBACK_STATUS_CHANGED), not just stopping raw PCM
data. This matters: `trigger` calls the D-Bus Pause()/Play() *methods* on the running
media_source.py service (not mpv's IPC socket directly), because only those methods emit the
PropertiesChanged signal mpris-proxy listens for -- an mpv-IPC-only pause would silently never
reach the headphones at the AVRCP layer at all, only stop audio data flowing.

Run alongside a second source (currently: the Pixel, connected and playing via its own normal
UI -- scripted Pixel-side triggering is a separate, not-yet-solved to-do, see
research_bot/docs/CONTEXT.md) and a running `btmon` capture (see research_bot/harness/README.md) to
observe the arbitration outcome across both connections.

This script does not run mpris-proxy or media_source.py's `serve` for you -- both are separate,
longer-lived processes with their own lifetimes. Start them once, separately:

    python3 media_source.py serve --socket /tmp/multipoint_probe_mpv.sock &
    mpris-proxy &

Usage:
    python3 multipoint_probe.py connect AC:80:0A:2E:43:60
    python3 multipoint_probe.py trigger pause
    python3 multipoint_probe.py trigger resume
"""
from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time

import blue_dbus
from media_source import MPRIS_BUS_NAME, MPRIS_PLAYER_IFACE


async def connect(address: str, adapter_name: str = "hci0") -> None:
    """Connect (not just pair) to an already-bonded target, so its A2DP/AVRCP profiles come up
    and PipeWire/WirePlumber exposes it as a routable audio sink."""
    import daily_use_lock

    if daily_use_lock.is_locked(address):
        raise SystemExit(
            f"{address} is daily-use-locked (see daily_use_lock.py) -- refusing to connect. "
            f"Run: python3 daily_use_lock.py unlock {address}"
        )

    bus = await blue_dbus.get_bus()
    device_path = await blue_dbus.find_device_path(bus, address, adapter_name)
    if device_path is None:
        raise SystemExit(
            f"{address} not known to bluetoothd yet -- pair it first "
            "(see pairing_probe.py), or run recon.py to (re)discover it."
        )
    device = await blue_dbus.get_interface(bus, blue_dbus.BLUEZ_SERVICE, device_path, blue_dbus.DEVICE_IFACE)
    props = await blue_dbus.device_props(bus, device_path)
    if not props.get("Paired") and not props.get("Bonded"):
        raise SystemExit(f"{address} is not paired/bonded -- run pairing_probe.py against it first.")

    await device.call_connect()
    print(f"connected to {address}", file=sys.stderr)

    # Give WirePlumber a moment to create the audio sink node, then find and select it.
    await asyncio.sleep(2)
    sink_id = _find_wireplumber_sink_for(address)
    if sink_id:
        subprocess.run(["wpctl", "set-default", sink_id], check=False)
        print(f"set default audio sink to node {sink_id} (matched by BT address)", file=sys.stderr)
    else:
        print(
            f"WARNING: could not find a WirePlumber sink node for {address} -- "
            "audio may not route to this device. Check `wpctl status` manually, then "
            "`wpctl set-default <id>` by hand before starting media_source.py.",
            file=sys.stderr,
        )


def _find_wireplumber_sink_for(address: str) -> str | None:
    """Best-effort: match a wpctl sink node whose name contains the device's address
    (colon-normalized, as PipeWire node names typically do: bluez_output.AC_80_0A_2E_43_60.1)."""
    normalized = address.upper().replace(":", "_")
    try:
        out = subprocess.run(["wpctl", "status"], capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    for line in out.splitlines():
        if normalized in line and "bluez_output" in line:
            # wpctl status lines look like: " │  *   55. bluez_output.AC_80_..  [vol: 1.00]"
            for token in line.strip().split():
                if token.rstrip(".").isdigit():
                    return token.rstrip(".")
    return None


async def trigger(action: str) -> None:
    """Call the real MPRIS Pause()/Play() D-Bus method on the running media_source.py service
    -- not mpv's IPC socket directly -- so mpris-proxy's PropertiesChanged listener actually
    fires and relays the change out over AVRCP."""
    from dbus_next.aio import MessageBus
    from dbus_next import BusType

    session_bus = await MessageBus(bus_type=BusType.SESSION).connect()
    introspection = await session_bus.introspect(MPRIS_BUS_NAME, "/org/mpris/MediaPlayer2")
    obj = session_bus.get_proxy_object(MPRIS_BUS_NAME, "/org/mpris/MediaPlayer2", introspection)
    player = obj.get_interface(MPRIS_PLAYER_IFACE)

    ts = time.time()
    if action == "pause":
        await player.call_pause()
    elif action == "resume":
        await player.call_play()
    else:
        raise SystemExit(f"unknown action: {action}")

    print(json.dumps({
        "action": action,
        "wall_clock": ts,
        "iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts)),
    }))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("connect", help="connect (not pair) to an already-bonded target, select it as audio sink")
    c.add_argument("address")
    c.add_argument("--adapter", default="hci0")

    t = sub.add_parser(
        "trigger",
        help="trigger a real pause/resume via media_source.py's MPRIS methods, logging the exact wall-clock time",
    )
    t.add_argument("action", choices=["pause", "resume"])

    args = ap.parse_args(argv)

    if args.cmd == "connect":
        asyncio.run(connect(args.address, args.adapter))
    elif args.cmd == "trigger":
        asyncio.run(trigger(args.action))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
