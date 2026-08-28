from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gunnm_mm.disc import Mode2Image, Replacement, inventory, patch_image, resolve_image, verify_image
from gunnm_mm.errors import GunnmToolError
from gunnm_mm.synthetic import build_project


class DiscTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="gunnm-disc-")
        self.root = Path(self.temporary.name)
        build_project(self.root)
        self.image = self.root / "input/synthetic.bin"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_inventory_and_cue_are_consistent(self) -> None:
        manifest = inventory(self.image)
        self.assertEqual(manifest["raw_sectors"], 24)
        self.assertEqual([row["path"] for row in manifest["files"]], ["/DIALOG.LDP", "/FONT.KNJ", "/FONT.TIM"])
        self.assertEqual(resolve_image(self.root / "input/synthetic.cue"), self.image.resolve())
        self.assertTrue(verify_image(self.image)["passed"])

    def test_corrupt_sector_is_rejected(self) -> None:
        damaged = self.root / "damaged.bin"
        raw = bytearray(self.image.read_bytes())
        raw[21 * 2352 + 24] ^= 0x01
        damaged.write_bytes(raw)
        result = verify_image(damaged)
        self.assertIn(21, result["edc_ecc_failures"])
        self.assertFalse(result["passed"])

    def test_wrong_sector_size_is_rejected(self) -> None:
        broken = self.root / "broken.bin"
        broken.write_bytes(self.image.read_bytes() + b"x")
        with self.assertRaises(GunnmToolError):
            inventory(broken)

    def test_fixed_patch_round_trips(self) -> None:
        manifest = inventory(self.image)
        row = next(item for item in manifest["files"] if item["path"] == "/FONT.KNJ")
        source = self.root / "replacement.knj"
        source.write_bytes(Mode2Image(self.image).read_extent(row["lba"], row["size"])[::-1])
        output = self.root / "fixed.bin"
        report = patch_image(self.image, output, [Replacement("/FONT.KNJ", source)])
        self.assertTrue(report["verification"]["passed"])
        patched = inventory(output)
        patched_row = next(item for item in patched["files"] if item["path"] == "/FONT.KNJ")
        self.assertEqual(Mode2Image(output).read_extent(patched_row["lba"], patched_row["size"]), source.read_bytes())

    def test_relocation_updates_extent_and_volume(self) -> None:
        source = self.root / "larger.ldp"
        source.write_bytes((b"fictional-relocated-payload" * 150)[:3000])
        output = self.root / "relocated.bin"
        report = patch_image(self.image, output, [Replacement("/DIALOG.LDP", source, "relocate")])
        self.assertEqual(report["verification"]["sector_count"], 26)
        manifest = inventory(output)
        row = next(item for item in manifest["files"] if item["path"] == "/DIALOG.LDP")
        self.assertEqual((row["lba"], row["size"]), (24, 3000))
        self.assertEqual(Mode2Image(output).read_extent(row["lba"], row["size"]), source.read_bytes())


if __name__ == "__main__":
    unittest.main()

