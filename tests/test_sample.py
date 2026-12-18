import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from wcview.sample import HEADER, interval, parse_stat


class Counters(unittest.TestCase):
    def test_comm(self):
        raw = b"12 (a ) b\n) R " + b"0 " * 10 + b"7 4 " + b"0 " * 6 + b"31 0 256"
        self.assertEqual(parse_stat(raw), (11, 31, 256))

    def test_incomplete_or_dead(self):
        for raw in [b"bad", b"1 (a) Z " + b"0 " * 21]:
            with self.assertRaises(ValueError):
                parse_stat(raw)

    def test_multicore(self):
        self.assertEqual(interval((0, 0, 1, 0), (500000000, 125, 1, 256), 100, 4096),
                         ("250.000", "1.000", "", ""))

    def test_discontinuities(self):
        for after in [(10, 4, 2, 0), (10, 1, 1, 0), (5, 4, 1, 0)]:
            with self.assertRaises(ValueError):
                interval((5, 3, 1, 0), after, 100, 4096)


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux procfs")
class Capture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "trace.csv"

    def capture(self, *args):
        return subprocess.run([sys.executable, "-m", "wcview.sample", "--out", str(self.path),
                               "--interval-ms", "50", "--count", "2", *args],
                              capture_output=True, timeout=10).returncode

    def test_demo(self):
        self.assertEqual(self.capture("--demo"), 0)
        rows = list(csv.reader(self.path.read_text().splitlines()))
        self.assertEqual(rows[0], list(HEADER))
        self.assertEqual(len(rows), 3)
        for cpu, rss, used, cap in rows[1:]:
            self.assertGreaterEqual(float(cpu), 0)
            self.assertGreater(float(rss), 0)
            self.assertEqual((used, cap), ("", ""))

    def test_same_user(self):
        self.assertEqual(self.capture("--pid", str(os.getpid())), 0)

    def test_no_overwrite(self):
        self.path.write_text("keep")
        self.assertEqual(self.capture("--demo"), 2)
        self.assertEqual(self.path.read_text(), "keep")

    def test_bad_args(self):
        for args in [("--pid", "0"), ("--demo", "--count", "0"), ("--demo", "--interval-ms", "1")]:
            self.assertEqual(self.capture(*args), 2)
            self.assertFalse(self.path.exists())
