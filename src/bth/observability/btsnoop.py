"""btsnoop format writer (linktype 1002 — HCI UART/H4).

btsnoop is the universal Wireshark-compatible BR/EDR/LE capture format.
We emit one file per Link by default; the writer is per-node-friendly so
the engineer can wrap multiple writers if they want per-side captures.
"""
from __future__ import annotations

import struct
from pathlib import Path

from bth.observability.clock import Clock

_BTSNOOP_MAGIC = b"btsnoop\x00"
_BTSNOOP_VERSION = 1
_BTSNOOP_DATALINK_HCI_UART = 1002
_EPOCH_OFFSET_US = 0x00DCDDB30F2F8000


class BtsnoopWriter:
    def __init__(self, path: Path, clock: Clock) -> None:
        self._fh = Path(path).open("wb")
        self._clock = clock
        self._fh.write(_BTSNOOP_MAGIC)
        self._fh.write(struct.pack(">II", _BTSNOOP_VERSION, _BTSNOOP_DATALINK_HCI_UART))

    def write_hci(self, *, direction: str, packet: bytes, flags: int) -> None:
        if direction not in ("tx", "rx"):
            raise ValueError(f"direction must be tx|rx, got {direction!r}")
        ts_us = _EPOCH_OFFSET_US + self._clock.now_ms() * 1000
        bts_flags = (flags & ~0x01) | (1 if direction == "rx" else 0)
        record_header = struct.pack(
            ">IIIIQ",
            len(packet),
            len(packet),
            bts_flags,
            0,
            ts_us,
        )
        self._fh.write(record_header)
        self._fh.write(packet)

    def close(self) -> None:
        self._fh.close()
