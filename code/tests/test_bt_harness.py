import struct
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CODE_ROOT = PROJECT_ROOT / "code"
sys.path.insert(0, str(CODE_ROOT))

from bt_harness import HarnessError, extract_capture, parser, select_devices
from android.btsnooz import BTSNOOP_HEADER, BtsnoozError, convert_bugreport

LOG_ROOT = PROJECT_ROOT / "logs"


class BtsnoozTests(unittest.TestCase):
    def test_converts_checked_in_bugreport(self):
        report = LOG_ROOT / "phone_bugreport" / "dumpstate-2026-05-13-22-56-30.txt"
        converted = convert_bugreport(report.read_bytes())
        self.assertTrue(converted.startswith(BTSNOOP_HEADER))
        self.assertGreater(len(converted), 16)

    def test_rejects_missing_section(self):
        with self.assertRaises(BtsnoozError):
            convert_bugreport(b"no bluetooth data")

    def test_records_have_valid_boundaries(self):
        report = LOG_ROOT / "phone_bugreport" / "dumpstate-2026-05-13-22-56-30.txt"
        data = convert_bugreport(report.read_bytes())
        offset = 16
        count = 0
        while offset < len(data):
            self.assertGreaterEqual(len(data) - offset, 24)
            _, captured, _, _, _ = struct.unpack_from(">IIIIQ", data, offset)
            self.assertGreater(captured, 0)
            offset += 24 + captured
            count += 1
        self.assertEqual(offset, len(data))
        self.assertGreater(count, 10)

    def test_extracts_raw_capture_from_zip(self):
        source = LOG_ROOT / "phone_bugreport.zip"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "capture.btsnoop"
            name, size = extract_capture(source, output)
            self.assertTrue(output.read_bytes().startswith(b"btsnoop\x00"))
            self.assertEqual(size, output.stat().st_size)
            self.assertTrue(name.endswith("btsnoop_hci.log"))


class MultiCaptureTests(unittest.TestCase):
    def test_multi_capture_parses_two_devices(self):
        args = parser().parse_args(
            [
                "multi-capture",
                "--devices",
                "phone-serial",
                "tablet-serial",
                "--duration",
                "600",
            ]
        )
        self.assertEqual(args.devices, ["phone-serial", "tablet-serial"])
        self.assertEqual(args.duration, 600)

    def test_multi_capture_rejects_duplicate_device(self):
        with self.assertRaises(HarnessError):
            select_devices(["same-serial", "same-serial"])


if __name__ == "__main__":
    unittest.main()
