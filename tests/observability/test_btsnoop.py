import struct

import pytest

from bth.observability.btsnoop import BtsnoopWriter
from bth.observability.clock import FakeClock


def test_btsnoop_writes_valid_header(tmp_path):
    p = tmp_path / "trace.btsnoop"
    w = BtsnoopWriter(p, clock=FakeClock())
    w.close()
    data = p.read_bytes()
    assert data[:8] == b"btsnoop\x00"
    version = struct.unpack(">I", data[8:12])[0]
    datalink = struct.unpack(">I", data[12:16])[0]
    assert version == 1
    assert datalink == 1002


def test_btsnoop_writes_records(tmp_path):
    clock = FakeClock()
    p = tmp_path / "trace.btsnoop"
    w = BtsnoopWriter(p, clock=clock)
    clock.advance(10)
    w.write_hci(direction="tx", packet=b"\x01\x02\x03", flags=0x00)
    clock.advance(15)
    w.write_hci(direction="rx", packet=b"\x04\x05", flags=0x01)
    w.close()
    data = p.read_bytes()
    assert len(data) == 16 + 24 + 3 + 24 + 2


def test_btsnoop_invalid_direction_raises(tmp_path):
    w = BtsnoopWriter(tmp_path / "x.btsnoop", clock=FakeClock())
    with pytest.raises(ValueError):
        w.write_hci(direction="sideways", packet=b"\x00", flags=0)
    w.close()
