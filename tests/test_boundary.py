from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gunnm_mm.boundary import Policy, content_errors, path_errors


class BoundaryTests(unittest.TestCase):
    def policy(self) -> Policy:
        return Policy(
            root=Path.cwd(),
            maximum=1024,
            root_files=frozenset({"README.md"}),
            prefixes=("docs/", "src/", "tests/"),
            denied_suffixes=frozenset({".bin", ".zip"}),
            media={},
        )

    def test_forbidden_binary_cannot_hide_behind_txt(self) -> None:
        raw_sector = b"\x00" + b"\xFF" * 10 + b"\x00" + bytes(2340)
        self.assertIn("raw CD sector magic", content_errors("docs/disc.txt", raw_sector))

    def test_private_corpus_field_in_json_is_rejected(self) -> None:
        key = "source_" + "japanese_tagged"
        errors = content_errors("docs/example.json", ('{"' + key + '":"private"}').encode())
        self.assertTrue(any("private corpus field" in error for error in errors))

    def test_credentials_and_machine_paths_are_rejected(self) -> None:
        bearer = "Authorization: Bear" + "er " + "A" * 24
        self.assertIn("bearer credential", content_errors("docs/a.md", bearer.encode()))
        machine = "C:" + "\\" + "Users" + "\\" + "Example" + "\\file"
        self.assertIn("machine-specific absolute path", content_errors("docs/a.md", machine.encode()))

    def test_renamed_png_is_rejected(self) -> None:
        data = b"\x89PNG\r\n\x1a\n" + bytes(16)
        self.assertIn("PNG content uses a misleading extension", content_errors("docs/logo.dat", data))

    def test_path_and_size_allowlist(self) -> None:
        policy = self.policy()
        self.assertFalse(path_errors("README.md", b"ok", policy))
        self.assertIn("path prefix is not allowlisted", path_errors("private/data.json", b"{}", policy))
        self.assertIn("forbidden suffix: .bin", path_errors("docs/image.bin", b"", policy))
        self.assertTrue(any("exceeds" in item for item in path_errors("docs/large.md", bytes(1025), policy)))


if __name__ == "__main__":
    unittest.main()

