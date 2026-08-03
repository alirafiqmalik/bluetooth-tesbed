#!/usr/bin/env python3
"""Capture and extract Android Bluetooth diagnostics through ADB."""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import zipfile

from android.btsnooz import BTSNOOP_HEADER, BtsnoozError, convert_bugreport


class HarnessError(RuntimeError):
    """A capture operation cannot continue."""


def adb(serial: str, *args: str, check: bool = True, text: bool = True):
    command = ["adb", "-s", serial, *args]
    return subprocess.run(command, check=check, capture_output=True, text=text)


def select_device(requested: str | None) -> str:
    if not shutil.which("adb"):
        raise HarnessError("adb is not installed or is not in PATH.")
    result = subprocess.run(["adb", "devices"], check=True, capture_output=True, text=True)
    devices = []
    unavailable = []
    for line in result.stdout.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 2:
            continue
        if fields[1] == "device":
            devices.append(fields[0])
        else:
            unavailable.append(f"{fields[0]} ({fields[1]})")
    if requested:
        if requested not in devices:
            detail = ", ".join(devices + unavailable) or "none"
            raise HarnessError(f"Device {requested!r} is not ready. ADB devices: {detail}")
        return requested
    if len(devices) != 1:
        detail = ", ".join(devices + unavailable) or "none"
        raise HarnessError(f"Connect one device or use --serial. ADB devices: {detail}")
    return devices[0]


def select_devices(requested: list[str]) -> list[str]:
    """Make sure that all requested ADB devices are ready."""
    if len(requested) < 2:
        raise HarnessError("Specify at least two device serial numbers.")
    if len(set(requested)) != len(requested):
        raise HarnessError("Each device serial number must be unique.")
    return [select_device(serial) for serial in requested]


def shell_text(serial: str, command: str, check: bool = True) -> str:
    result = adb(serial, "shell", command, check=check)
    return result.stdout.strip()


def device_info(serial: str) -> dict[str, str]:
    properties = {
        "manufacturer": "ro.product.manufacturer",
        "model": "ro.product.model",
        "android_release": "ro.build.version.release",
        "sdk": "ro.build.version.sdk",
        "build": "ro.build.fingerprint",
    }
    info = {name: shell_text(serial, f"getprop {prop}") for name, prop in properties.items()}
    info["serial"] = serial
    info["bluetooth_hci_log"] = shell_text(
        serial, "settings get secure bluetooth_hci_log", check=False
    )
    info["bluetooth_btsnoop_log_mode"] = shell_text(
        serial, "settings get global bluetooth_btsnoop_log_mode", check=False
    )
    return info


def bluetooth_is_on(serial: str) -> bool:
    state = shell_text(serial, "dumpsys bluetooth_manager | head -n 8", check=False)
    return "State:         ON" in state or "enabled: true" in state.lower()


def command_doctor(args: argparse.Namespace) -> int:
    serial = select_device(args.serial)
    info = device_info(serial)
    print(json.dumps(info, indent=2))
    print(f"bluetooth_on: {str(bluetooth_is_on(serial)).lower()}")
    if info["bluetooth_hci_log"] not in ("1", "true") and info[
        "bluetooth_btsnoop_log_mode"
    ] != "full":
        print("warning: Full HCI snoop logging does not appear to be enabled.")
        print("Run: python3 code/bt_harness.py enable-snoop")
    return 0


def command_enable_snoop(args: argparse.Namespace) -> int:
    serial = select_device(args.serial)
    adb(serial, "shell", "settings", "put", "secure", "bluetooth_hci_log", "1")
    adb(
        serial,
        "shell",
        "settings",
        "put",
        "global",
        "bluetooth_btsnoop_log_mode",
        "full",
    )
    print("Enabled the Android HCI snoop settings.")
    print("Turn Bluetooth off and on before the capture. This disconnects active devices.")
    print("Some Android builds require a phone restart after this change.")
    return 0


def write_snapshot(serial: str, destination: Path) -> None:
    commands = {
        "bluetooth_manager.txt": "dumpsys bluetooth_manager",
        "audio.txt": "dumpsys audio",
        "media_session.txt": "dumpsys media_session",
    }
    for name, command in commands.items():
        result = adb(serial, "shell", command, check=False)
        (destination / name).write_text(result.stdout + result.stderr, errors="replace")


def stop_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.send_signal(signal.SIGINT)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def unique_session(root: Path, label: str) -> Path:
    safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in label).strip("_")
    stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    base = root / f"{stamp}-{safe_label or 'bluetooth'}"
    candidate = base
    number = 2
    while candidate.exists():
        candidate = Path(f"{base}-{number}")
        number += 1
    candidate.mkdir(parents=True)
    return candidate


def extract_capture(archive: Path, output: Path) -> tuple[str, int]:
    """Extract the largest raw btsnoop file, or decode a btsnooz section."""
    if not zipfile.is_zipfile(archive):
        data = archive.read_bytes()
        converted = data if data.startswith(BTSNOOP_HEADER[:8]) else convert_bugreport(data)
        output.write_bytes(converted)
        return ("raw input" if converted is data else "btsnooz summary", len(converted))

    raw_candidates: list[tuple[int, int, str, bytes]] = []
    text_candidates: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(archive) as report:
        for item in report.infolist():
            name = item.filename.lower()
            basename = Path(name).name
            if item.is_dir():
                continue
            if basename.startswith("btsnoop_hci") or basename.endswith(".btsnoop"):
                data = report.read(item)
                if data.startswith(b"btsnoop\x00"):
                    # Prefer the active log to a larger rotated or backup log.
                    priority = 2 if basename == "btsnoop_hci.log" else 1
                    raw_candidates.append((priority, len(data), item.filename, data))
            elif name.endswith(".txt") and item.file_size < 200 * 1024 * 1024:
                text_candidates.append((item.filename, report.read(item)))
    if raw_candidates:
        _, size, name, data = max(raw_candidates)
        output.write_bytes(data)
        return name, size
    for name, data in text_candidates:
        try:
            converted = convert_bugreport(data)
        except BtsnoozError:
            continue
        output.write_bytes(converted)
        return f"btsnooz in {name}", len(converted)
    raise HarnessError("The bugreport has no raw btsnoop file or btsnooz summary.")


def run_bugreport(serial: str, destination: Path) -> None:
    command = ["adb", "-s", serial, "bugreport", str(destination)]
    result = subprocess.run(command)
    if result.returncode:
        raise HarnessError(f"adb bugreport failed with status {result.returncode}.")
    if destination.is_dir():
        archives = sorted(destination.glob("*.zip"), key=lambda path: path.stat().st_mtime)
        if not archives:
            raise HarnessError("adb did not create a bugreport archive.")
        archives[-1].replace(destination.with_suffix(".zip"))


def command_capture(args: argparse.Namespace) -> int:
    serial = select_device(args.serial)
    if not bluetooth_is_on(serial):
        raise HarnessError("Bluetooth is off on the Android device.")
    session = unique_session(args.output.resolve(), args.label)
    before = session / "before"
    after = session / "after"
    before.mkdir()
    after.mkdir()
    start_host = datetime.now(timezone.utc)
    start_device = shell_text(serial, "date --iso-8601=ns", check=False)
    metadata = {
        "device": device_info(serial),
        "host_start_utc": start_host.isoformat(),
        "device_start": start_device,
        "label": args.label,
    }
    (session / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    write_snapshot(serial, before)

    log_file = (session / "logcat.txt").open("wb")
    log_process = subprocess.Popen(
        ["adb", "-s", serial, "logcat", "-b", "all", "-v", "threadtime"],
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    btmon_process = None
    btmon_log = None
    if args.laptop_btmon:
        if not shutil.which("btmon"):
            stop_process(log_process)
            log_file.close()
            raise HarnessError("btmon is not installed on the laptop.")
        btmon_log = (session / "btmon.log").open("wb")
        btmon_process = subprocess.Popen(
            ["btmon", "-w", str(session / "laptop.btsnoop")],
            stdout=btmon_log,
            stderr=subprocess.STDOUT,
        )
        time.sleep(0.25)
        if btmon_process.poll() is not None:
            btmon_log.close()
            stop_process(log_process)
            log_file.close()
            detail = (session / "btmon.log").read_text(errors="replace").strip()
            raise HarnessError(f"btmon could not start: {detail}")
        metadata["laptop_btmon"] = True
    print(f"Capture directory: {session}")
    print("Reproduce the disconnect/reconnect loop now.")
    try:
        if args.duration:
            print(f"The log capture will stop after {args.duration:g} seconds.")
            time.sleep(args.duration)
        else:
            input("Press Enter immediately after the loop starts... ")
    except (KeyboardInterrupt, EOFError):
        print("\nStopping the live log capture.")
    finally:
        event_host = datetime.now(timezone.utc)
        event_device = shell_text(serial, "date --iso-8601=ns", check=False)
        stop_process(log_process)
        log_file.close()
        if btmon_process is not None:
            stop_process(btmon_process)
        if btmon_log is not None:
            btmon_log.close()

    metadata.update(
        {
            "event_host_utc": event_host.isoformat(),
            "event_device": event_device,
            "host_elapsed_seconds": (event_host - start_host).total_seconds(),
        }
    )
    (session / "EVENT.txt").write_text(
        f"Observed failure near host UTC {event_host.isoformat()}\n"
        f"Observed failure near device time {event_device}\n"
    )
    write_snapshot(serial, after)
    archive = session / "bugreport.zip"
    print("Collecting the Android bugreport. This operation can take several minutes.")
    run_bugreport(serial, archive)
    capture = session / "bluetooth.btsnoop"
    source, size = extract_capture(archive, capture)
    metadata.update({"snoop_source": source, "snoop_bytes": size})
    (session / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Wrote {capture} ({size:,} bytes; source: {source})")
    print("Open bluetooth.btsnoop in Wireshark and use EVENT.txt as the time marker.")
    return 0


def command_multi_capture(args: argparse.Namespace) -> int:
    """Capture synchronized Android logs from two or more devices."""
    serials = select_devices(args.devices)
    disabled = [serial for serial in serials if not bluetooth_is_on(serial)]
    if disabled:
        raise HarnessError(f"Bluetooth is off on these devices: {', '.join(disabled)}")

    session = unique_session(args.output.resolve(), args.label)
    start_host = datetime.now(timezone.utc)
    devices: list[dict] = []
    log_processes: list[tuple[subprocess.Popen[bytes], object]] = []
    try:
        for index, serial in enumerate(serials, start=1):
            info = device_info(serial)
            safe_model = "".join(
                character if character.isalnum() or character in "-_" else "_"
                for character in info["model"]
            ).strip("_")
            directory = session / f"device-{index}-{safe_model or serial}"
            before = directory / "before"
            after = directory / "after"
            before.mkdir(parents=True)
            after.mkdir()
            entry = {
                "serial": serial,
                "info": info,
                "directory": directory,
                "before": before,
                "after": after,
                "device_start": shell_text(serial, "date --iso-8601=ns", check=False),
            }
            devices.append(entry)
            write_snapshot(serial, before)
            log_file = (directory / "logcat.txt").open("wb")
            process = subprocess.Popen(
                ["adb", "-s", serial, "logcat", "-b", "all", "-v", "threadtime"],
                stdout=log_file,
                stderr=subprocess.STDOUT,
            )
            log_processes.append((process, log_file))

        metadata = {
            "label": args.label,
            "host_start_utc": start_host.isoformat(),
            "devices": [
                {
                    "serial": entry["serial"],
                    "info": entry["info"],
                    "device_start": entry["device_start"],
                    "directory": entry["directory"].name,
                }
                for entry in devices
            ],
        }
        (session / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
        print(f"Capture directory: {session}")
        for entry in devices:
            print(f"Logging {entry['info']['model']} ({entry['serial']})")
        if args.duration:
            print(f"The synchronized capture will stop after {args.duration:g} seconds.")
            time.sleep(args.duration)
        else:
            input("Press Enter immediately after the failure starts... ")
    except (KeyboardInterrupt, EOFError):
        print("\nStopping the synchronized log capture.")
    finally:
        event_host = datetime.now(timezone.utc)
        for process, log_file in log_processes:
            stop_process(process)
            log_file.close()

    device_events = {}
    for entry in devices:
        serial = entry["serial"]
        device_events[serial] = shell_text(serial, "date --iso-8601=ns", check=False)
        write_snapshot(serial, entry["after"])
    (session / "EVENT.txt").write_text(
        f"Observed failure near host UTC {event_host.isoformat()}\n"
        + "".join(
            f"{serial}: {timestamp}\n" for serial, timestamp in device_events.items()
        )
    )

    print("Collecting bugreports from all devices in parallel.")
    errors = []
    with ThreadPoolExecutor(max_workers=len(devices)) as executor:
        futures = {
            executor.submit(
                run_bugreport, entry["serial"], entry["directory"] / "bugreport.zip"
            ): entry
            for entry in devices
        }
        for future in as_completed(futures):
            entry = futures[future]
            try:
                future.result()
                capture = entry["directory"] / "bluetooth.btsnoop"
                source, size = extract_capture(entry["directory"] / "bugreport.zip", capture)
                entry["snoop_source"] = source
                entry["snoop_bytes"] = size
                print(f"Wrote {capture} ({size:,} bytes)")
            except (HarnessError, OSError, subprocess.CalledProcessError) as error:
                entry["error"] = str(error)
                errors.append(f"{entry['serial']}: {error}")

    metadata.update(
        {
            "event_host_utc": event_host.isoformat(),
            "host_elapsed_seconds": (event_host - start_host).total_seconds(),
            "device_events": device_events,
            "results": [
                {
                    key: entry[key]
                    for key in ("serial", "snoop_source", "snoop_bytes", "error")
                    if key in entry
                }
                for entry in devices
            ],
        }
    )
    (session / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    if errors:
        raise HarnessError("Some device captures failed: " + "; ".join(errors))
    print("Open each bluetooth.btsnoop file and correlate it with EVENT.txt.")
    return 0


def command_extract(args: argparse.Namespace) -> int:
    source, size = extract_capture(args.bugreport, args.output)
    print(f"Wrote {args.output} ({size:,} bytes; source: {source})")
    return 0


def command_analyze(args: argparse.Namespace) -> int:
    if not shutil.which("tshark"):
        raise HarnessError("tshark is not installed. Open the capture in Wireshark instead.")
    display_filter = (
        "bthci_evt.code == 0x03 || bthci_evt.code == 0x05 || btavrcp || btavdtp"
    )
    command = ["tshark", "-r", str(args.capture), "-Y", display_filter]
    result = subprocess.run(command, text=True, capture_output=True)
    if result.returncode:
        raise HarnessError(result.stderr.strip() or "tshark could not read the capture.")

    detail_command = [
        "tshark",
        "-r",
        str(args.capture),
        "-Y",
        "bthci_evt.code == 0x03 || bthci_evt.code == 0x05",
        "-T",
        "fields",
        "-E",
        "separator=,",
        "-E",
        "quote=d",
        "-e",
        "frame.number",
        "-e",
        "frame.time",
        "-e",
        "bthci_evt.code",
        "-e",
        "bthci_evt.bd_addr",
        "-e",
        "bthci_evt.connection_handle",
        "-e",
        "bthci_evt.status",
        "-e",
        "bthci_evt.reason",
    ]
    details = subprocess.run(detail_command, text=True, capture_output=True)
    if details.returncode:
        raise HarnessError(details.stderr.strip() or "tshark could not decode HCI events.")
    status_names = {"0x00": "success", "0x04": "page timeout"}
    reason_names = {
        "0x08": "connection timeout",
        "0x13": "remote user terminated connection",
        "0x16": "local host terminated connection",
    }
    detail_lines = []
    for row in csv.reader(io.StringIO(details.stdout)):
        if len(row) != 7:
            continue
        frame, timestamp, event, address, handle, status, reason = row
        kind = "connect" if event == "0x03" else "disconnect"
        result_code = status if kind == "connect" else reason
        result_name = (
            status_names.get(result_code, "unknown")
            if kind == "connect"
            else reason_names.get(result_code, "unknown")
        )
        detail_lines.append(
            f"{frame}\t{timestamp}\t{kind}\t{address}\t{handle}\t"
            f"{result_code}\t{result_name}"
        )
    output = result.stdout.rstrip() + "\n\nHCI connection details\n"
    output += "frame\ttime\tevent\taddress\thandle\tcode\tmeaning\n"
    output += "\n".join(detail_lines) + "\n"
    args.output.write_text(output)
    print(f"Wrote {args.output} ({len(result.stdout.splitlines()):,} matching packets)")
    return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--serial", help="ADB device serial number")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="show the device and snoop status").set_defaults(
        function=command_doctor
    )
    commands.add_parser("enable-snoop", help="enable full HCI snoop logging").set_defaults(
        function=command_enable_snoop
    )
    capture = commands.add_parser("capture", help="capture one reproduction")
    capture.add_argument("--output", type=Path, default=Path("logs/captures"))
    capture.add_argument("--label", default="multipoint-pause")
    capture.add_argument("--duration", type=float, help="capture duration in seconds")
    capture.add_argument(
        "--laptop-btmon",
        action="store_true",
        help="also capture the local Linux Bluetooth controller with btmon",
    )
    capture.set_defaults(function=command_capture)
    multi = commands.add_parser(
        "multi-capture", help="capture synchronized logs from multiple Android devices"
    )
    multi.add_argument(
        "--devices",
        nargs="+",
        required=True,
        metavar="SERIAL",
        help="two or more ADB device serial numbers",
    )
    multi.add_argument("--output", type=Path, default=Path("logs/captures"))
    multi.add_argument("--label", default="multipoint-phone-tablet")
    multi.add_argument("--duration", type=float, help="capture duration in seconds")
    multi.set_defaults(function=command_multi_capture)
    extract = commands.add_parser("extract", help="extract btsnoop from an existing bugreport")
    extract.add_argument("bugreport", type=Path)
    extract.add_argument("-o", "--output", type=Path, default=Path("bluetooth.btsnoop"))
    extract.set_defaults(function=command_extract)
    analyze = commands.add_parser("analyze", help="make a short packet timeline with tshark")
    analyze.add_argument("capture", type=Path)
    analyze.add_argument("-o", "--output", type=Path, default=Path("packet_timeline.txt"))
    analyze.set_defaults(function=command_analyze)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.function(args)
    except (HarnessError, OSError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
