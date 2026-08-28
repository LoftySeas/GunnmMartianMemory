from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from gunnm_mm.disc import Mode2Image, inventory
from gunnm_mm.errors import GunnmToolError
from gunnm_mm.synthetic import build_project
from gunnm_mm.text import DialogueBlock, control_signature, import_language, inspect_dialogue, sign_language, validate_language
from gunnm_mm.util import dump_jsonl, load_jsonl


class TextTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="gunnm-text-")
        self.root = Path(self.temporary.name)
        build_project(self.root)
        image = self.root / "input/synthetic.bin"
        row = next(item for item in inventory(image)["files"] if item["path"] == "/DIALOG.LDP")
        self.dialogue = self.root / "dialogue.ldp"
        self.dialogue.write_bytes(Mode2Image(image).read_extent(row["lba"], row["size"]))
        self.language = self.root / "locales/x-orbit/dialogue.jsonl"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_noop_parse_roundtrip_is_exact(self) -> None:
        report = inspect_dialogue(self.dialogue)
        self.assertTrue(report["roundtrip_identical"])
        raw = self.dialogue.read_bytes()
        self.assertEqual(DialogueBlock.locate(raw).serialize(), raw)

    def test_language_compiles_and_remains_parseable(self) -> None:
        output = self.root / "translated.ldp"
        report = import_language(self.dialogue, self.language, output)
        self.assertEqual(report["replaced_entries"], 2)
        self.assertTrue(report["roundtrip_parseable"])
        self.assertNotEqual(output.read_bytes(), self.dialogue.read_bytes())

    def test_source_hash_mismatch_is_rejected(self) -> None:
        rows = load_jsonl(self.language)
        rows[0]["source_sha256"] = "0" * 64
        bad = self.root / "bad-hash.jsonl"
        bad.write_text(dump_jsonl(rows), encoding="utf-8")
        result = validate_language(self.dialogue, bad)
        self.assertFalse(result["passed"])
        with self.assertRaises(GunnmToolError):
            import_language(self.dialogue, bad, self.root / "never.ldp")

    def test_control_signature_mismatch_is_rejected(self) -> None:
        rows = load_jsonl(self.language)
        rows[0]["target"] += "-{@@}-"
        bad = self.root / "bad-control.jsonl"
        bad.write_text(dump_jsonl(rows), encoding="utf-8")
        result = validate_language(self.dialogue, bad)
        self.assertIn("control signature mismatch: DIALOG.LDP|1", result["errors"])
        signed = self.root / "signed.jsonl"
        sign_language(bad, signed)
        self.assertTrue(validate_language(self.dialogue, signed)["passed"])

    def test_duplicate_keys_are_rejected(self) -> None:
        rows = load_jsonl(self.language)
        duplicate = self.root / "duplicate.jsonl"
        duplicate.write_text(dump_jsonl([rows[0], rows[0]]), encoding="utf-8")
        self.assertIn("language file contains duplicate keys", validate_language(self.dialogue, duplicate)["errors"])

    def test_capacity_overflow_is_rejected(self) -> None:
        rows = load_jsonl(self.language)
        rows[0]["target"] = "A" * 3000
        rows[0]["control_signature"] = control_signature(rows[0]["target"])
        bad = self.root / "overflow.jsonl"
        bad.write_text(dump_jsonl(rows), encoding="utf-8")
        with self.assertRaises(GunnmToolError):
            import_language(self.dialogue, bad, self.root / "overflow.ldp")


if __name__ == "__main__":
    unittest.main()
