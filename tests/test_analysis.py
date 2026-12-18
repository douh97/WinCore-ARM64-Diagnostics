import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

from wcdiag import analyze, HEADER


def read(data, limit=None):
    return analyze(io.StringIO(HEADER + ",cpu0_pct,cpu1_pct\n" + data), limit)


class Analysis(unittest.TestCase):
    def test_reference(self):
        with open("examples/vm.csv") as f:
            self.assertEqual(analyze(f, 512), json.loads(Path("examples/expected.json").read_text()))

    def test_weighting(self):
        result = read("1,1,,,100,0\n9,1,,,0,100")
        self.assertEqual(result["cpu_mean_pct"], [10, 90])
        self.assertEqual(result["busy_cores"], 1)

    def test_missing(self):
        result = read("1,0,,,0,0")
        for key in ["jit_ge90_ms", "jit_peak_pct", "rss_at_limit_ms"]:
            self.assertIsNone(result[key])

    def test_thresholds(self):
        result = read("3,1,9,10,75,25\n1,0,9,20,74,25", 1)
        for key in ["jit_ge90_ms", "rss_at_limit_ms", "cpu_gap_ge50pp_ms"]:
            self.assertEqual(result[key], 3)

    def test_bad_samples(self):
        for row in ["", "0,0,,,0,0", "1,-1,,,0,0", "1,1,2,1,0,0",
                    "1,1,0,0,0,0", "1,1,,2,0,0", "1,1,2,,0,0",
                    "1,1,,,0,101", "1,1,,,0,-1", "nan,0,,,0,0",
                    "1,inf,,,0,0", "1,1,,,0", "1,1,,,0,0,0"]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                read(row)

    def test_header(self):
        for suffix in ["", ",cpu1_pct", ",cpu0_pct,cpu0_pct"]:
            with self.assertRaises(ValueError):
                analyze(io.StringIO(HEADER + suffix + "\n1,2,,,0"))

    def test_limit(self):
        with self.assertRaises(ValueError):
            read("1,1,,,0,0", 0)

    def test_stdin(self):
        run = subprocess.run([sys.executable, "wcdiag.py", "-", "--json"], text=True,
                             input=Path("examples/vm.csv").read_text(), capture_output=True, check=True)
        self.assertEqual(json.loads(run.stdout)["duration_ms"], 500)

    def test_reject_without_echo(self):
        run = subprocess.run([sys.executable, "wcdiag.py", "-"], text=True,
                             input=HEADER + ",cpu0_pct\n1,private-data,,,0", capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertNotIn("private-data", run.stderr)
