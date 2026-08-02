#!/usr/bin/env python3
"""Convert Android btsnooz data in a bugreport to a btsnoop capture."""

from __future__ import annotations

import argparse
import base64
import binascii
import io
from pathlib import Path
import re
import struct
import sys
import zlib

BTSNOOP_HEADER = b"btsnoop\x00\x00\x00\x00\x01\x00\x00\x03\xea"
BTSNOOP_EPOCH_DELTA = 0x00DC_DDB3_0F2F_8000
BEGIN = b"--- BEGIN:BTSNOOP_LOG_SUMMARY"
END = b"--- END:BTSNOOP_LOG_SUMMARY"

_INBOUND_TYPES = {0x10, 0x11, 0x12, 0x17}
_HCI_TYPES = {
    0x20: 0x01,  # command
    0x11: 0x02,  # ACL
    0x21: 0x02,
    0x12: 0x03,  # SCO
    0x22: 0x03,
    0x10: 0x04,  # event
    0x17: 0x05,  # ISO/vendor framing
    0x2D: 0x05,
}


class BtsnoozError(ValueError):
    """The btsnooz input is absent or malformed."""


def extract_btsnooz(report: bytes) -> bytes:
    """Return the decoded btsnooz block from Android bugreport text."""
    start = report.find(BEGIN)
    if start < 0:
        raise BtsnoozError("No btsnooz section was found in the bugreport.")
    start = report.find(b"\n", start)
    stop = report.find(END, start + 1)
    if start < 0 or stop < 0:
        raise BtsnoozError("The btsnooz section is incomplete.")
    encoded = re.sub(rb"\s+", b"", report[start:stop])
    try:
        return base64.b64decode(encoded, validate=True)
    except binascii.Error as error:
        raise BtsnoozError(f"The btsnooz section is not valid base64: {error}") from error


def _records(data: bytes, version: int) -> list[tuple[int, int, int, bytes]]:
    """Parse records as (captured length, packet length, delta, packet)."""
    header_size = 7 if version == 1 else 9
    offset = 0
    records: list[tuple[int, int, int, bytes]] = []
    while offset < len(data):
        if len(data) - offset < header_size:
            raise BtsnoozError(f"A record header is truncated at byte {offset}.")
        if version == 1:
            length, delta, snooz_type = struct.unpack_from("=HIb", data, offset)
            packet_length = length
        else:
            length, packet_length, delta, snooz_type = struct.unpack_from(
                "=HHIb", data, offset
            )
        if length < 1:
            raise BtsnoozError(f"A record has an invalid length at byte {offset}.")
        payload_start = offset + header_size
        payload_stop = payload_start + length - 1
        if payload_stop > len(data):
            raise BtsnoozError(f"A record payload is truncated at byte {offset}.")
        hci_type = _HCI_TYPES.get(snooz_type, 0x02)
        packet = bytes((hci_type,)) + data[payload_start:payload_stop]
        records.append((length, packet_length, delta, packet))
        offset = payload_stop
    return records


def decode_btsnooz(snooz: bytes) -> bytes:
    """Convert a complete btsnooz byte stream to btsnoop bytes."""
    if len(snooz) < 10:
        raise BtsnoozError("The btsnooz stream is too short.")
    version, last_timestamp = struct.unpack_from("=bQ", snooz)
    if version not in (1, 2):
        raise BtsnoozError(f"Unsupported btsnooz version: {version}")
    try:
        decompressed = zlib.decompress(snooz[9:])
    except zlib.error as error:
        raise BtsnoozError(f"The btsnooz data cannot be decompressed: {error}") from error

    records = _records(decompressed, version)
    timestamp = last_timestamp + BTSNOOP_EPOCH_DELTA - sum(r[2] for r in records)
    output = io.BytesIO()
    output.write(BTSNOOP_HEADER)
    offset = 0
    for captured_length, packet_length, delta, packet in records:
        timestamp += delta
        # Read the signed snooz type from the record again only for direction.
        snooz_type_offset = offset + (6 if version == 1 else 8)
        snooz_type = struct.unpack_from("=b", decompressed, snooz_type_offset)[0]
        direction = 1 if snooz_type in _INBOUND_TYPES else 0
        output.write(struct.pack(">IIIIQ", packet_length, captured_length, direction, 0, timestamp))
        output.write(packet)
        offset += (7 if version == 1 else 9) + captured_length - 1
    return output.getvalue()


def convert_bugreport(report: bytes) -> bytes:
    """Convert the first btsnooz block in bugreport text to btsnoop bytes."""
    return decode_btsnooz(extract_btsnooz(report))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bugreport", type=Path, help="Android bugreport text file")
    parser.add_argument("-o", "--output", type=Path, help="output file (default: stdout)")
    args = parser.parse_args(argv)
    try:
        converted = convert_bugreport(args.bugreport.read_bytes())
    except (OSError, BtsnoozError) as error:
        parser.exit(1, f"error: {error}\n")
    if args.output:
        args.output.write_bytes(converted)
        print(f"Wrote {args.output} ({len(converted):,} bytes)")
    else:
        sys.stdout.buffer.write(converted)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
