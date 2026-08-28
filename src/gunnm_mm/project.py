from __future__ import annotations

import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .errors import GunnmToolError
from .util import sha256_file


PROJECT_TEMPLATE = """# Local paths belong here; this file is ignored by Git.
schema_version = 1
profile = "profiles/gunnm-martian-memory.json"
input_image = "input/game.bin"
expected_input_sha256 = "REPLACE_WITH_SHA256"
workdir = ".gunnm-work"
output_image = "dist/game-translated.bin"
locale = "xx-example"

[files]
dialogue = "/DIALOG.LDP"
font_knj = "/FONT.KNJ"
font_tim = "/FONT.TIM"

[language]
dialogue = "locales/xx-example/dialogue.jsonl"
font_updates = "locales/xx-example/font-updates.json"
character_map = ""
"""


def _path(root: Path, value: object, *, optional: bool = False) -> Path | None:
    if value == "" and optional:
        return None
    if not isinstance(value, str) or not value:
        raise GunnmToolError("project path fields must be non-empty strings")
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (root / candidate).resolve()


@dataclass(frozen=True)
class ProjectConfig:
    config_path: Path
    root: Path
    profile: Path
    input_image: Path
    expected_input_sha256: str
    workdir: Path
    output_image: Path
    locale: str
    dialogue_iso_path: str
    font_knj_iso_path: str
    font_tim_iso_path: str
    dialogue_language: Path
    font_updates: Path | None
    character_map: Path | None

    @classmethod
    def load(cls, path: Path) -> "ProjectConfig":
        resolved = path.resolve()
        root = resolved.parent
        document = tomllib.loads(resolved.read_text(encoding="utf-8"))
        if document.get("schema_version") != 1:
            raise GunnmToolError("project schema_version must be 1")
        files = document.get("files")
        language = document.get("language")
        if not isinstance(files, dict) or not isinstance(language, dict):
            raise GunnmToolError("project must contain [files] and [language] tables")
        locale = document.get("locale")
        locale_pattern = re.compile(r"^(?:[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*|x(?:-[A-Za-z0-9]{1,8})+)$")
        if not isinstance(locale, str) or not locale_pattern.fullmatch(locale):
            raise GunnmToolError("locale must be a non-empty BCP 47-style tag")
        expected = document.get("expected_input_sha256", "")
        if not isinstance(expected, str):
            raise GunnmToolError("expected_input_sha256 must be text")
        return cls(
            config_path=resolved,
            root=root,
            profile=_path(root, document.get("profile")),
            input_image=_path(root, document.get("input_image")),
            expected_input_sha256=expected,
            workdir=_path(root, document.get("workdir")),
            output_image=_path(root, document.get("output_image")),
            locale=locale,
            dialogue_iso_path=str(files.get("dialogue", "")),
            font_knj_iso_path=str(files.get("font_knj", "")),
            font_tim_iso_path=str(files.get("font_tim", "")),
            dialogue_language=_path(root, language.get("dialogue")),
            font_updates=_path(root, language.get("font_updates", ""), optional=True),
            character_map=_path(root, language.get("character_map", ""), optional=True),
        )

    def profile_document(self) -> dict:
        value = json.loads(self.profile.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or value.get("schema") != "gunnm-game-profile-v1":
            raise GunnmToolError("profile must use schema gunnm-game-profile-v1")
        return value


def doctor(config_path: Path) -> dict:
    checks: list[dict] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": passed, "detail": detail})

    record("python", sys.version_info >= (3, 11), sys.version.split()[0])
    try:
        project = ProjectConfig.load(config_path)
        record("project", True, str(project.config_path))
    except (OSError, ValueError, GunnmToolError) as error:
        record("project", False, str(error))
        return {"schema": "gunnm-doctor-v1", "checks": checks, "passed": False}
    for name, path in (
        ("profile", project.profile),
        ("input_image", project.input_image),
        ("dialogue_language", project.dialogue_language),
    ):
        record(name, path.is_file(), str(path))
    for name, path in (("font_updates", project.font_updates), ("character_map", project.character_map)):
        record(name, path is None or path.is_file(), "disabled" if path is None else str(path))
    try:
        project.profile_document()
        record("profile_schema", True, "gunnm-game-profile-v1")
    except (OSError, ValueError, GunnmToolError) as error:
        record("profile_schema", False, str(error))
    if project.input_image.is_file() and project.expected_input_sha256:
        actual = sha256_file(project.input_image)
        record("input_sha256", actual.lower() == project.expected_input_sha256.lower(), actual)
    else:
        record("input_sha256", False, "missing image or expected_input_sha256")
    return {"schema": "gunnm-doctor-v1", "checks": checks, "passed": all(row["passed"] for row in checks)}
