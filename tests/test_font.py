from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from gunnm_mm.disc import Mode2Image, inventory
from gunnm_mm.font import Tim4Bpp, inject_glyph, inspect_font, validate_font
from gunnm_mm.synthetic import build_project


class FontTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="gunnm-font-")
        self.root = Path(self.temporary.name)
        build_project(self.root)
        image = self.root / "input/synthetic.bin"
        manifest = inventory(image)
        for iso_path, name in (("/FONT.KNJ", "font.knj"), ("/FONT.TIM", "font.tim")):
            row = next(item for item in manifest["files"] if item["path"] == iso_path)
            (self.root / name).write_bytes(Mode2Image(image).read_extent(row["lba"], row["size"]))
        self.knj = self.root / "font.knj"
        self.tim = self.root / "font.tim"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_font_roundtrip_and_capacity(self) -> None:
        result = inspect_font(self.knj, self.tim)
        self.assertTrue(result["passed"])
        self.assertEqual(result["glyph_capacity"], 76)
        self.assertTrue(result["tim_roundtrip_identical"])

    def test_glyph_injection_changes_only_tim(self) -> None:
        output = self.root / "injected.tim"
        result = inject_glyph(self.knj, self.tim, "8140", self.root / "glyph-star.json", output)
        self.assertNotEqual(result["source_sha256"], result["output_sha256"])
        self.assertTrue(validate_font(self.knj, output)["passed"])
        bitmap = Tim4Bpp.parse(output.read_bytes()).extract_glyph(0)
        self.assertGreater(sum(sum(row) for row in bitmap), 0)

    def test_duplicate_code_is_rejected(self) -> None:
        duplicate = self.root / "duplicate.knj"
        duplicate.write_bytes(struct.pack("<4H", 0x8140, 0x8140, 0x8142, 0x8143))
        result = validate_font(duplicate, self.tim)
        self.assertFalse(result["passed"])
        self.assertTrue(result["duplicate_codes"])


if __name__ == "__main__":
    unittest.main()

