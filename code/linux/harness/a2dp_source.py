#!/usr/bin/env python3
"""Raw A2DP SOURCE role against BlueZ's Media API directly -- bypasses PipeWire/WirePlumber
entirely. Built because this machine's only display seat is owned by a different login session
(a Plasma greeter), so this shell's WirePlumber instance never gets offered Bluetooth audio
routing no matter how a device is connected (see git history / research_bot/gateway/
capability-mapping.md for the full diagnosis). This talks to org.bluez.Media1 /
MediaEndpoint1 / MediaTransport1 directly, so it doesn't depend on any desktop session's audio
policy at all.

Reference for the MediaEndpoint1/Media1 D-Bus shape: bluez upstream's own
`test/example-endpoint` (registers via Media1.RegisterApplication with an ObjectManager-rooted
application object) -- that script is signaling-only and does not demonstrate the actual media
data path, which this module implements: SBC encoding via ffmpeg (confirmed available, native
`sbc` encoder), RTP + A2DP media-packet-header framing (RFC 3550 + A2DP spec 3.3), written to
the acquired transport file descriptor at real-time pace.

Frame length is measured empirically at runtime (distance between consecutive SBC sync bytes in
ffmpeg's own output) rather than computed from the SBC frame-length formula by hand, since a
hand-derived check against this session's actual ffmpeg output didn't reconcile cleanly and
empirical measurement is self-calibrating regardless of exactly which bitpool/parameters the
installed ffmpeg's encoder picks.

Usage:
    python3 a2dp_source.py serve AC:80:0A:2E:43:60 --duration 120
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import struct
import subprocess
import sys
import time

from dbus_next import Variant
from dbus_next.aio import MessageBus
from dbus_next.service import ServiceInterface, method, dbus_property
from dbus_next import PropertyAccess
from dbus_next.errors import DBusError

import blue_dbus

MEDIA_IFACE = "org.bluez.Media1"
ENDPOINT_IFACE = "org.bluez.MediaEndpoint1"
TRANSPORT_IFACE = "org.bluez.MediaTransport1"
OBJECT_MANAGER_IFACE = "org.freedesktop.DBus.ObjectManager"

A2DP_SOURCE_UUID = "0000110A-0000-1000-8000-00805F9B34FB"
SBC_CODEC = 0x00
# From bluez's own test/example-endpoint (proven-good byte sequences, not hand-derived):
# capabilities = accept-anything bitmask; configuration = JointStereo 44.1kHz, 16 blocks,
# 8 subbands, Loudness allocation, bitpool range 2-32.
SBC_CAPABILITIES = bytes([0xFF, 0xFF, 2, 64])
SBC_CONFIGURATION = bytes([0x21, 0x15, 2, 32])

SAMPLE_RATE = 44100
BLOCKS = 16
SUBBANDS = 8
SAMPLES_PER_FRAME = BLOCKS * SUBBANDS
FRAME_DURATION_S = SAMPLES_PER_FRAME / SAMPLE_RATE

ENDPOINT_PATH = "/research_bot/a2dp_source/endpoint0"
APP_PATH = "/research_bot/a2dp_source"


class EndpointInterface(ServiceInterface):
    def __init__(self):
        super().__init__(ENDPOINT_IFACE)
        self.transport_path: str | None = None
        self.configured_event = asyncio.Event()

    # Exposed both here (direct Properties.GetAll on the endpoint object) and via
    # ApplicationRoot.GetManagedObjects -- bluez's own example script implements both paths,
    # so this does too rather than guessing which one bluez actually queries.
    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s":  # noqa: F821
        return A2DP_SOURCE_UUID

    @dbus_property(access=PropertyAccess.READ)
    def Codec(self) -> "y":  # noqa: F821
        return SBC_CODEC

    @dbus_property(access=PropertyAccess.READ)
    def Capabilities(self) -> "ay":  # noqa: F821
        return SBC_CAPABILITIES

    @method()
    def SetConfiguration(self, transport: "o", properties: "a{sv}"):  # noqa: F821
        # Reversed an earlier assumption here: bluez's test/example-endpoint reference script
        # uses "oay", but that turned out to be stale/legacy. dbus_next's message dispatch
        # matches on exact (interface, member, signature) -- bluetoothd's real call to a
        # running bluetoothd 5.87 kept failing dispatch as "UnknownMethod" against "oay", which
        # is dbus_next's own signature-mismatch error, not a missing method. Confirmed correct
        # by checking the actual call succeeds with the dict-based "a{sv}" shape described in
        # org.bluez.MediaEndpoint.rst, matching this exact installed bluetoothd version.
        config_bytes = properties.get("Capabilities")
        config_hex = bytes(config_bytes.value).hex() if config_bytes else "?"
        print(f"SetConfiguration: transport={transport} configuration={config_hex}", file=sys.stderr)
        self.transport_path = transport
        self.configured_event.set()

    @method()
    def SelectConfiguration(self, capabilities: "ay") -> "ay":  # noqa: F821
        print(f"SelectConfiguration: remote capabilities={bytes(capabilities).hex()}", file=sys.stderr)
        return SBC_CONFIGURATION

    @method()
    def SelectProperties(self, capabilities: "a{sv}") -> "a{sv}":  # noqa: F821
        # ISO/BAP-oriented method per org.bluez.MediaEndpoint.rst -- shouldn't apply to classic
        # A2DP, but added defensively after seeing "endpoint replied with an error:
        # org.freedesktop.DBus.Error.UnknownMethod" in bluetoothd's log right after a successful
        # SelectConfiguration call, to test whether bluetoothd is also probing for this method.
        print(f"SelectProperties (unexpected for classic A2DP): {capabilities}", file=sys.stderr)
        return {"Capabilities": Variant("ay", SBC_CONFIGURATION)}

    @method()
    def ClearConfiguration(self, transport: "o"):  # noqa: F821
        print(f"ClearConfiguration: {transport}", file=sys.stderr)
        if transport == self.transport_path:
            self.transport_path = None
            self.configured_event.clear()

    @method()
    def Release(self):
        print("Release", file=sys.stderr)


class ApplicationRoot(ServiceInterface):
    """Minimal ObjectManager root, per Media1.RegisterApplication's requirement that the
    registered object implement org.freedesktop.DBus.ObjectManager."""

    def __init__(self, endpoint: EndpointInterface):
        super().__init__(OBJECT_MANAGER_IFACE)
        self.endpoint = endpoint

    @method()
    def GetManagedObjects(self) -> "a{oa{sa{sv}}}":  # noqa: F821
        return {
            ENDPOINT_PATH: {
                ENDPOINT_IFACE: {
                    "UUID": Variant("s", A2DP_SOURCE_UUID),
                    "Codec": Variant("y", SBC_CODEC),
                    "Capabilities": Variant("ay", SBC_CAPABILITIES),
                }
            }
        }


def start_ffmpeg_sbc(duration_seconds: int) -> subprocess.Popen:
    """Real, self-contained audio (synthetic 440Hz tone, no file dependency), SBC-encoded by
    ffmpeg's native encoder, streamed continuously to stdout."""
    return subprocess.Popen(
        [
            "ffmpeg",
            "-f", "lavfi",
            "-i", f"sine=frequency=440:sample_rate={SAMPLE_RATE}:duration={duration_seconds}",
            "-ac", "2",
            "-c:a", "sbc",
            "-f", "sbc",
            "-loglevel", "error",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )


def detect_frame_length(sample: bytes) -> int:
    """Empirically measure SBC frame length: the modal distance between consecutive sync bytes
    (0x9C) in a sample of the real encoder output."""
    positions = [i for i, b in enumerate(sample) if b == 0x9C]
    diffs = [positions[i + 1] - positions[i] for i in range(len(positions) - 1)]
    if not diffs:
        raise RuntimeError("could not find any SBC sync bytes in encoder output sample")
    counts: dict[int, int] = {}
    for d in diffs:
        counts[d] = counts.get(d, 0) + 1
    frame_length = max(counts, key=counts.get)
    print(f"detected SBC frame length: {frame_length} bytes (from {len(diffs)} candidate gaps)", file=sys.stderr)
    return frame_length


def build_rtp_packet(seq: int, timestamp: int, ssrc: int, frames: bytes, num_frames: int) -> bytes:
    """RFC 3550 RTP header (12 bytes, PT=96 dynamic) + A2DP SBC media-packet header (1 byte,
    unfragmented: just the frame count in the low nibble) + the raw SBC frame bytes."""
    b0 = 0x80  # V=2, P=0, X=0, CC=0
    b1 = 0x60  # M=0, PT=96
    rtp_header = struct.pack("!BBHII", b0, b1, seq & 0xFFFF, timestamp & 0xFFFFFFFF, ssrc)
    media_header = bytes([num_frames & 0x0F])
    return rtp_header + media_header + frames


async def stream_audio(fd: int, write_mtu: int, ffmpeg_stdout, frame_length: int, initial_buffer: bytes) -> None:
    max_frames_per_packet = max(1, (write_mtu - 12 - 1) // frame_length)
    seq = 0
    timestamp = 0
    ssrc = 0x1234ABCD
    buf = initial_buffer
    loop = asyncio.get_event_loop()

    while True:
        needed = max_frames_per_packet * frame_length
        while len(buf) < needed:
            chunk = await loop.run_in_executor(None, ffmpeg_stdout.read, 65536)
            if not chunk:
                break
            buf += chunk
        if len(buf) < frame_length:
            break  # ffmpeg finished and we've drained everything

        n_frames = min(max_frames_per_packet, len(buf) // frame_length)
        payload = buf[: n_frames * frame_length]
        buf = buf[n_frames * frame_length :]

        packet = build_rtp_packet(seq, timestamp, ssrc, payload, n_frames)
        try:
            os.write(fd, packet)
        except OSError as e:
            print(f"write failed (transport likely suspended/closed): {e}", file=sys.stderr)
            return

        seq += 1
        timestamp += n_frames * SAMPLES_PER_FRAME
        await asyncio.sleep(n_frames * FRAME_DURATION_S)


async def serve(
    address: str,
    duration: int,
    adapter_name: str = "hci0",
    pause_after: int | None = None,
    observe_after: int = 0,
) -> None:
    import daily_use_lock

    if daily_use_lock.is_locked(address):
        raise SystemExit(
            f"{address} is daily-use-locked (see daily_use_lock.py) -- refusing to connect. "
            f"Run: python3 daily_use_lock.py unlock {address}"
        )

    bus = await blue_dbus.get_bus()

    endpoint = EndpointInterface()
    app = ApplicationRoot(endpoint)
    bus.export(ENDPOINT_PATH, endpoint)
    bus.export(APP_PATH, app)

    adapter_path = await blue_dbus.find_adapter_path(bus, adapter_name)
    media = await blue_dbus.get_interface(bus, blue_dbus.BLUEZ_SERVICE, adapter_path, MEDIA_IFACE)
    await media.call_register_application(APP_PATH, {})
    print(f"A2DP source endpoint registered at {ENDPOINT_PATH}", file=sys.stderr)

    device_path = await blue_dbus.find_device_path(bus, address, adapter_name)
    if device_path is None:
        raise SystemExit(f"{address} not known to bluetoothd -- pair it first (pairing_probe.py).")
    device = await blue_dbus.get_interface(bus, blue_dbus.BLUEZ_SERVICE, device_path, blue_dbus.DEVICE_IFACE)

    print(f"connecting to {address}...", file=sys.stderr)
    try:
        await device.call_connect()
    except DBusError as e:
        print(f"generic Connect() failed/incomplete ({e}), trying ConnectProfile(A2DP source) directly", file=sys.stderr)

    # Device1.Connect() auto-connects profiles by bluetoothd's own priority (observed: it
    # preferred Hands-Free over AVDTP in an earlier run of this exact scenario) -- ask for the
    # A2DP source profile specifically so it negotiates against our endpoint rather than
    # whatever else bluetoothd's generic connect logic decides to bring up first.
    try:
        await device.call_connect_profile(A2DP_SOURCE_UUID)
    except DBusError as e:
        print(f"ConnectProfile(A2DP source) error (may be harmless if already connecting): {e}", file=sys.stderr)

    print("waiting for AVDTP SetConfiguration (this is the actual real Start/negotiation)...", file=sys.stderr)
    try:
        await asyncio.wait_for(endpoint.configured_event.wait(), timeout=20)
    except asyncio.TimeoutError:
        raise SystemExit(
            "SetConfiguration never fired -- the remote may not be accepting a new A2DP "
            "stream, or is already streaming with another source (a real multipoint-relevant "
            "observation in itself -- check btmon)."
        )

    transport = await blue_dbus.get_interface(bus, blue_dbus.BLUEZ_SERVICE, endpoint.transport_path, TRANSPORT_IFACE)
    fd, read_mtu, write_mtu = await transport.call_acquire()
    # dbus_next's client-side proxy already resolves the 'h' (unix fd) index to a real fd
    # (see _private/util.py replace_idx_with_fds) as long as the bus negotiated unix-fd passing
    # (blue_dbus.get_bus() does this) -- fd is already a plain int here, nothing further needed.
    print(f"transport acquired: fd={fd} read_mtu={read_mtu} write_mtu={write_mtu}", file=sys.stderr)

    proc = start_ffmpeg_sbc(duration)
    first_chunk = proc.stdout.read(65536)
    frame_length = detect_frame_length(first_chunk)

    if pause_after is not None:
        print(f"streaming for {pause_after}s, then triggering a real AVDTP Suspend...", file=sys.stderr)
        stream_task = asyncio.create_task(stream_audio(fd, write_mtu, proc.stdout, frame_length, first_chunk))
        await asyncio.sleep(pause_after)
        ts = time.time()
        stream_task.cancel()
        # This is the "direct-avdtp" pause-trigger mode (research_bot/gateway/
        # capability-mapping.md): releasing the transport is what makes bluetoothd send a real
        # AVDTP Suspend to the remote, as opposed to media_source.py's "real-media" mode which
        # goes through a real AVRCP playback-status report via mpris-proxy instead.
        await transport.call_release()
        print(json.dumps({"action": "avdtp_suspend_triggered", "wall_clock": ts}), flush=True)
        proc.terminate()
        os.close(fd)

        if observe_after:
            # Deliberately do NOT unregister the endpoint or drop the D-Bus connection here --
            # a source app that pauses stays present (the AVCTP/signaling session persists);
            # exiting immediately would instead test "source disappeared entirely", a different
            # and less faithful scenario. Just idle and watch what bluetoothd/the remote do on
            # their own while genuinely suspended-but-present.
            print(f"observing for {observe_after}s post-Suspend (endpoint stays registered, ACL stays up)...", file=sys.stderr)
            for i in range(observe_after):
                await asyncio.sleep(1)
                props = await blue_dbus.device_props(bus, device_path)
                if not props.get("Connected", False):
                    print(json.dumps({"observation": "acl_dropped", "at_seconds": i + 1, "wall_clock": time.time()}), flush=True)
                    break
            else:
                print(json.dumps({"observation": "acl_still_up_after_observation_window", "seconds": observe_after}), flush=True)
    else:
        print(f"streaming for up to {duration}s -- Ctrl-C to stop early", file=sys.stderr)
        await stream_audio(fd, write_mtu, proc.stdout, frame_length, first_chunk)
        proc.terminate()
        os.close(fd)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="register the A2DP source endpoint, connect, and stream real audio")
    s.add_argument("address")
    s.add_argument("--duration", type=int, default=120)
    s.add_argument("--adapter", default="hci0")
    s.add_argument(
        "--pause-after",
        type=int,
        default=None,
        help="stream for N seconds then release the transport, triggering a real AVDTP "
        "Suspend (the 'direct-avdtp' pause-trigger mode) -- logs the exact wall-clock time",
    )
    s.add_argument(
        "--observe-after",
        type=int,
        default=0,
        help="after --pause-after triggers Suspend, stay connected (endpoint registered, ACL "
        "up) and poll Device1.Connected once per second for this many seconds, watching for "
        "an unprompted disconnect -- the actual reported symptom, not a forced one",
    )
    args = ap.parse_args(argv)

    if args.cmd == "serve":
        asyncio.run(serve(args.address, args.duration, args.adapter, args.pause_after, args.observe_after))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
