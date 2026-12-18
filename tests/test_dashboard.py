from pathlib import Path
import tempfile
import unittest
from subprocess import run
import sys


class Dashboard(unittest.TestCase):
    def test_export_and_preserve(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "report.html"
            cmd = [sys.executable, "wcdiag.py", "--dashboard", str(target)]
            run(cmd, check=True)
            self.assertEqual(target.read_bytes(), Path("wcview/dashboard.html").read_bytes())
            target.write_text("keep")
            self.assertEqual(run(cmd, capture_output=True).returncode, 2)
            self.assertEqual(target.read_text(), "keep")

    def test_no_silent_mode_switch(self):
        for args in [[], ["-", "--dashboard", "unused.html"]]:
            self.assertEqual(run([sys.executable, "wcdiag.py", *args], capture_output=True).returncode, 2)
