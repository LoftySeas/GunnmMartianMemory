from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gunnm_mm.pipeline import load_state, run_pipeline
from gunnm_mm.project import ProjectConfig, doctor
from gunnm_mm.synthetic import build_project
from gunnm_mm.util import sha256_file


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="gunnm-pipeline-")
        self.root = Path(self.temporary.name)
        build_project(self.root)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def project(self, locale: str) -> ProjectConfig:
        return ProjectConfig.load(self.root / f"gunnm-project.{locale}.toml")

    def test_doctor_and_two_locales(self) -> None:
        hashes = []
        for locale in ("x-orbit", "x-relay"):
            project = self.project(locale)
            self.assertTrue(doctor(project.config_path)["passed"])
            state = run_pipeline(project)
            self.assertEqual(state["status"], "completed")
            hashes.append(sha256_file(project.output_image))
        self.assertNotEqual(hashes[0], hashes[1])

    def test_interrupted_run_resumes_without_rebuilding_valid_stages(self) -> None:
        project = self.project("x-orbit")
        state = run_pipeline(project, stop_after="compile-text")
        self.assertEqual(state["status"], "interrupted")
        before = state["stages"]["compile-text"]["outputs"]
        resumed = run_pipeline(project, resume=True)
        self.assertEqual(resumed["status"], "completed")
        self.assertEqual(resumed["stages"]["compile-text"]["outputs"], before)
        self.assertFalse((project.workdir / "pipeline.lock.json").exists())

    def test_output_is_deterministic(self) -> None:
        first = self.project("x-orbit")
        run_pipeline(first)
        first_hash = sha256_file(first.output_image)
        second_root = self.root / "second"
        build_project(second_root)
        second = ProjectConfig.load(second_root / "gunnm-project.x-orbit.toml")
        run_pipeline(second)
        self.assertEqual(first_hash, sha256_file(second.output_image))

    def test_non_ascii_project_path(self) -> None:
        unicode_root = self.root / "fixture-非ASCII"
        build_project(unicode_root)
        project = ProjectConfig.load(unicode_root / "gunnm-project.x-relay.toml")
        self.assertEqual(run_pipeline(project)["status"], "completed")
        self.assertTrue(project.output_image.is_file())


if __name__ == "__main__":
    unittest.main()
