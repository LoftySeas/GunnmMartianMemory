from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import scripts.audit_release as audit_release


class ReleaseAuditTests(unittest.TestCase):
    def test_path_traversal_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            audit_release.safe_member("../private.bin")

    def test_unexpected_binary_in_archive_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gunnm-release-test-") as temporary:
            directory = Path(temporary)
            archive = directory / "unexpected.zip"
            with zipfile.ZipFile(archive, "w") as stream:
                stream.writestr("payload.bin", b"not the fictional fixture")
            with patch("builtins.print"):
                self.assertEqual(audit_release.main([str(directory)]), 1)


if __name__ == "__main__":
    unittest.main()

