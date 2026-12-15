import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "multilingual"


class MultilingualExample(unittest.TestCase):
    def test_reference(self):
        subprocess.run([sys.executable, str(EXAMPLE / "probe.py"), "--check"], check=True)

    def test_french_template(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "french"
            subprocess.run([
                sys.executable, str(EXAMPLE / "probe.py"),
                "--cases", str(EXAMPLE / "fr.json"), "--keep", str(output),
            ], check=True)
            data = json.loads((output / "results.json").read_text(encoding="utf-8"))
            french, = data["results"]
            self.assertEqual(french["locale"], "fr")
            self.assertEqual(french["lines"][0]["payload_hex"], "81 40 62 72 54 81 40")
            self.assertIn("ÉTÉ", (output / "report.html").read_text(encoding="utf-8"))
