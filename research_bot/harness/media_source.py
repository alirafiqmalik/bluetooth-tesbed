#!/usr/bin/env python3
"""Real audio source + real MPRIS media-session control, for the "real-media" pause-trigger
mode described in research_bot/gateway/capability-mapping.md.

Why this exists: BlueZ's AVRCP-Target-side reporting (EVENT_PLAYBACK_STATUS_CHANGED -- what a
connected sink/headphones actually observes when the source app pauses) is driven by BlueZ's own
`mpris-proxy` tool, which bridges any MPRIS2-compliant local media player over D-Bus into
`org.bluez.MediaPlayer1`. `mpv` has no built-in MPRIS2 support, so this script plays real audio
via mpv (a synthetic sine tone via lavfi -- no audio file dependency) and exposes a minimal
MPRIS2 `org.mpris.MediaPlayer2.Player` service backed by mpv's JSON IPC socket, so `mpris-proxy`
has something real to bridge. This is deliberately NOT "just stop sending PCM data": that would
only affect the AVDTP transport, not the AVRCP playback-status report the original bug scenario
is actually about (a user tapping pause in an app).

Requires `mpris-proxy` running separately (ships with BlueZ, already present on this system at
/usr/bin/mpris-proxy) once this script's MPRIS service is up and a BT device is the active
PipeWire audio-sink target:

    mpris-proxy &

Usage:
    python3 media_source.py serve                 # start playback + MPRIS service, blocks
    python3 media_source.py pause --socket S       # trigger a real pause (separate process)
    python3 media_source.py resume --socket S
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time

from dbus_next import PropertyAccess, Variant
from dbus_next.aio import MessageBus
from dbus_next.service import ServiceInterface, dbus_property, method

MPRIS_BUS_NAME = "org.mpris.MediaPlayer2.research_bot_media_source"
MPRIS_ROOT_IFACE = "org.mpris.MediaPlayer2"
MPRIS_PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"


class MpvIpc:
    """Thin client for mpv's --input-ipc-server JSON-lines Unix socket."""

    def __init__(self, socket_path: str):
        self.socket_path = socket_path

    def command(self, *args) -> dict | None:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(self.socket_path)
            s.sendall((json.dumps({"command": list(args)}) + "\n").encode())
            s.settimeout(2.0)
            try:
                data = s.recv(65536)
            except socket.timeout:
                return None
        for line in data.decode(errors="replace").splitlines():
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" in obj:
                return obj
        return None

    def set_pause(self, paused: bool) -> None:
        self.command("set_property", "pause", paused)

    def get_pause(self) -> bool:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(self.socket_path)
            s.sendall((json.dumps({"command": ["get_property", "pause"]}) + "\n").encode())
            s.settimeout(2.0)
            data = s.recv(65536)
        for line in data.decode(errors="replace").splitlines():
            obj = json.loads(line)
            if "data" in obj:
                return bool(obj["data"])
        return False


class RootInterface(ServiceInterface):
    def __init__(self):
        super().__init__(MPRIS_ROOT_IFACE)

    @dbus_property(access=PropertyAccess.READ)
    def Identity(self) -> "s":  # noqa: F821
        return "research_bot media_source (mpv-backed)"

    @dbus_property(access=PropertyAccess.READ)
    def CanQuit(self) -> "b":  # noqa: F821
        return False

    @dbus_property(access=PropertyAccess.READ)
    def CanRaise(self) -> "b":  # noqa: F821
        return False

    @dbus_property(access=PropertyAccess.READ)
    def HasTrackList(self) -> "b":  # noqa: F821
        return False

    @dbus_property(access=PropertyAccess.READ)
    def SupportedUriSchemes(self) -> "as":  # noqa: F821
        return []

    @dbus_property(access=PropertyAccess.READ)
    def SupportedMimeTypes(self) -> "as":  # noqa: F821
        return []

    @dbus_property(access=PropertyAccess.READ)
    def DesktopEntry(self) -> "s":  # noqa: F821
        return ""


class PlayerInterface(ServiceInterface):
    """The interface mpris-proxy actually bridges to org.bluez.MediaPlayer1."""

    def __init__(self, mpv: MpvIpc):
        super().__init__(MPRIS_PLAYER_IFACE)
        self.mpv = mpv
        self.events: list[dict] = []

    def _status(self) -> str:
        return "Paused" if self.mpv.get_pause() else "Playing"

    @dbus_property(access=PropertyAccess.READ)
    def PlaybackStatus(self) -> "s":  # noqa: F821
        return self._status()

    @dbus_property(access=PropertyAccess.READ)
    def CanPlay(self) -> "b":  # noqa: F821
        return True

    @dbus_property(access=PropertyAccess.READ)
    def CanPause(self) -> "b":  # noqa: F821
        return True

    @dbus_property(access=PropertyAccess.READ)
    def CanGoNext(self) -> "b":  # noqa: F821
        return False

    @dbus_property(access=PropertyAccess.READ)
    def CanGoPrevious(self) -> "b":  # noqa: F821
        return False

    @dbus_property(access=PropertyAccess.READ)
    def CanSeek(self) -> "b":  # noqa: F821
        return False

    @dbus_property(access=PropertyAccess.READ)
    def CanControl(self) -> "b":  # noqa: F821
        return True

    @dbus_property(access=PropertyAccess.READ)
    def Metadata(self) -> "a{sv}":  # noqa: F821
        return {
            "mpris:trackid": Variant("o", "/org/mpris/MediaPlayer2/track/1"),
            "xesam:title": Variant("s", "research_bot synthetic 440Hz tone"),
        }

    @dbus_property(access=PropertyAccess.READ)
    def Volume(self) -> "d":  # noqa: F821
        return 1.0

    @dbus_property(access=PropertyAccess.READ)
    def Rate(self) -> "d":  # noqa: F821
        return 1.0

    @dbus_property(access=PropertyAccess.READ)
    def MinimumRate(self) -> "d":  # noqa: F821
        return 1.0

    @dbus_property(access=PropertyAccess.READ)
    def MaximumRate(self) -> "d":  # noqa: F821
        return 1.0

    @dbus_property(access=PropertyAccess.READ)
    def Position(self) -> "x":  # noqa: F821
        return 0

    @dbus_property(access=PropertyAccess.READ)
    def LoopStatus(self) -> "s":  # noqa: F821
        return "None"

    @dbus_property(access=PropertyAccess.READ)
    def Shuffle(self) -> "b":  # noqa: F821
        return False

    def _record_and_emit(self, action: str) -> None:
        self.events.append({"action": action, "monotonic": time.monotonic(), "wall_clock": time.time()})
        self.emit_properties_changed({"PlaybackStatus": self._status()})

    @method()
    def Play(self):
        self.mpv.set_pause(False)
        self._record_and_emit("Play")

    @method()
    def Pause(self):
        self.mpv.set_pause(True)
        self._record_and_emit("Pause")

    @method()
    def PlayPause(self):
        paused = self.mpv.get_pause()
        self.mpv.set_pause(not paused)
        self._record_and_emit("PlayPause")

    @method()
    def Stop(self):
        self.mpv.set_pause(True)
        self._record_and_emit("Stop")


def start_mpv(ipc_socket: str, duration_seconds: int) -> subprocess.Popen:
    """Launch mpv playing a synthetic sine tone -- no audio-file dependency -- to the default
    (PipeWire-routed) audio sink, controllable via the given IPC socket."""
    return subprocess.Popen(
        [
            "mpv",
            "--no-video",
            "--demuxer=lavf",
            "--demuxer-lavf-format=lavfi",
            f"av://lavfi:sine=frequency=440:duration={duration_seconds}",
            "--loop=inf",
            f"--input-ipc-server={ipc_socket}",
            "--idle=no",
            "--really-quiet",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


async def serve(duration_seconds: int, ipc_socket: str | None) -> None:
    ipc_socket = ipc_socket or os.path.join(tempfile.gettempdir(), f"media_source_mpv_{os.getpid()}.sock")
    proc = start_mpv(ipc_socket, duration_seconds)
    print(f"mpv started (pid {proc.pid}), ipc socket: {ipc_socket}", file=sys.stderr)

    for _ in range(50):
        if os.path.exists(ipc_socket):
            break
        await asyncio.sleep(0.1)
    else:
        raise RuntimeError(f"mpv IPC socket {ipc_socket} never appeared")

    mpv = MpvIpc(ipc_socket)
    bus = await MessageBus().connect()  # session bus by default
    root = RootInterface()
    player = PlayerInterface(mpv)
    bus.export("/org/mpris/MediaPlayer2", root)
    bus.export("/org/mpris/MediaPlayer2", player)
    await bus.request_name(MPRIS_BUS_NAME)
    print(f"MPRIS service up: {MPRIS_BUS_NAME}", file=sys.stderr)
    print(f"IPC_SOCKET={ipc_socket}", flush=True)  # for a controller process to discover

    try:
        await asyncio.Event().wait()  # block forever; Ctrl-C to stop
    finally:
        proc.terminate()


def control(action: str, ipc_socket: str) -> None:
    mpv = MpvIpc(ipc_socket)
    if action == "pause":
        mpv.set_pause(True)
    elif action == "resume":
        mpv.set_pause(False)
    else:
        raise ValueError(action)
    print(f"{action}: pause={mpv.get_pause()} at {time.time()}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    serve_p = sub.add_parser("serve", help="start mpv playback + the MPRIS D-Bus service (blocks)")
    serve_p.add_argument("--duration", type=int, default=3600, help="tone loop segment length in seconds")
    serve_p.add_argument("--socket", help="mpv IPC socket path (default: a temp path, printed on start)")

    for name in ("pause", "resume"):
        p = sub.add_parser(name, help=f"trigger a real {name} via mpv's IPC socket directly")
        p.add_argument("--socket", required=True, help="the IPC_SOCKET printed by `serve`")

    args = ap.parse_args(argv)

    if args.cmd == "serve":
        asyncio.run(serve(args.duration, args.socket))
    else:
        control(args.cmd, args.socket)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
