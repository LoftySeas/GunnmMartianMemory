from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from .disc import Mode2Image, Replacement, extract_files, inventory, patch_image, verify_image
from .errors import GunnmToolError
from .font import inject_glyph, validate_font
from .project import ProjectConfig
from .text import import_language, inspect_dialogue
from .util import atomic_write_json, sha256_file


STAGES = ("inspect", "extract", "compile-text", "compile-font", "patch", "verify")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _config_hash(project: ProjectConfig) -> str:
    return sha256_file(project.config_path)


def _safe_name(iso_path: str) -> str:
    return PurePosixPath(iso_path).name


def _state_path(project: ProjectConfig) -> Path:
    return project.workdir / "pipeline-state.json"


def _lock_path(project: ProjectConfig) -> Path:
    return project.workdir / "pipeline.lock.json"


def load_state(project: ProjectConfig) -> dict:
    path = _state_path(project)
    if not path.is_file():
        return {
            "schema": "gunnm-pipeline-state-v1",
            "config_sha256": _config_hash(project),
            "status": "not-started",
            "stages": {},
        }
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("schema") != "gunnm-pipeline-state-v1":
        raise GunnmToolError("pipeline state schema is not supported")
    return value


def pipeline_plan(project: ProjectConfig) -> dict:
    state = load_state(project)
    return {
        "schema": "gunnm-pipeline-plan-v1",
        "config_sha256": _config_hash(project),
        "state": state["status"],
        "stages": [
            {"name": stage, "status": state.get("stages", {}).get(stage, {}).get("status", "pending")}
            for stage in STAGES
        ],
        "output_image": str(project.output_image),
    }


def _outputs_valid(record: dict) -> bool:
    outputs = record.get("outputs")
    if not isinstance(outputs, dict):
        return False
    return all(Path(path).is_file() and sha256_file(Path(path)) == digest for path, digest in outputs.items())


def _write_state(project: ProjectConfig, state: dict) -> None:
    project.workdir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(_state_path(project), state)


def _acquire(project: ProjectConfig, resume: bool) -> dict:
    project.workdir.mkdir(parents=True, exist_ok=True)
    lock_path = _lock_path(project)
    config_hash = _config_hash(project)
    if resume:
        if not lock_path.is_file():
            raise GunnmToolError("there is no interrupted pipeline to resume")
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        if lock.get("config_sha256") != config_hash:
            raise GunnmToolError("project config changed after the interrupted run")
        return lock
    payload = {
        "schema": "gunnm-pipeline-lock-v1",
        "pid": os.getpid(),
        "created_at": _now(),
        "config_sha256": config_hash,
    }
    try:
        descriptor = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError as error:
        raise GunnmToolError("pipeline lock exists; use pipeline resume after inspecting status") from error
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return payload


def _extracted_path(project: ProjectConfig, iso_path: str) -> Path:
    relative = PurePosixPath(iso_path.lstrip("/"))
    return project.workdir.joinpath("extracted", *relative.parts)


def _run_stage(project: ProjectConfig, stage: str) -> dict:
    if stage == "inspect":
        result = inventory(project.input_image)
        if result["image_sha256"].lower() != project.expected_input_sha256.lower():
            raise GunnmToolError("input image SHA-256 does not match the project lock")
        path = project.workdir / "disc-inventory.json"
        atomic_write_json(path, result)
        return {"outputs": {str(path): sha256_file(path)}, "summary": {"files": len(result["files"])}}

    if stage == "extract":
        target = project.workdir / "extracted"
        result = extract_files(
            project.input_image,
            target,
            [project.dialogue_iso_path, project.font_knj_iso_path, project.font_tim_iso_path],
        )
        outputs = {row["output"]: row["sha256"] for row in result["files"]}
        outputs[str(target / "extraction-manifest.json")] = sha256_file(target / "extraction-manifest.json")
        return {"outputs": outputs, "summary": {"files": len(result["files"])}}

    if stage == "compile-text":
        source = _extracted_path(project, project.dialogue_iso_path)
        output = project.workdir / "compiled" / _safe_name(project.dialogue_iso_path)
        result = import_language(source, project.dialogue_language, output, project.character_map)
        report = project.workdir / "compiled" / "dialogue-import.json"
        atomic_write_json(report, result)
        return {"outputs": {str(output): sha256_file(output), str(report): sha256_file(report)}, "summary": result}

    if stage == "compile-font":
        knj = _extracted_path(project, project.font_knj_iso_path)
        source_tim = _extracted_path(project, project.font_tim_iso_path)
        output = project.workdir / "compiled" / _safe_name(project.font_tim_iso_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        if project.font_updates is None:
            shutil.copyfile(source_tim, output)
            updates = []
        else:
            document = json.loads(project.font_updates.read_text(encoding="utf-8"))
            updates = document.get("updates", [])
            if not isinstance(updates, list):
                raise GunnmToolError("font-updates.json must contain an updates array")
            current = source_tim
            for index, update in enumerate(updates):
                if not isinstance(update, dict) or "code" not in update or "bitmap" not in update:
                    raise GunnmToolError(f"invalid font update at index {index}")
                bitmap = Path(update["bitmap"])
                if not bitmap.is_absolute():
                    bitmap = (project.font_updates.parent / bitmap).resolve()
                step_output = output if index == len(updates) - 1 else project.workdir / "compiled" / f"font-step-{index}.tim"
                inject_glyph(knj, current, str(update["code"]), bitmap, step_output)
                current = step_output
            if not updates:
                shutil.copyfile(source_tim, output)
        validation = validate_font(knj, output, project.character_map)
        if not validation["passed"]:
            raise GunnmToolError("compiled font failed validation: " + "; ".join(validation["errors"]))
        report = project.workdir / "compiled" / "font-validation.json"
        atomic_write_json(report, validation)
        return {"outputs": {str(output): sha256_file(output), str(report): sha256_file(report)}, "summary": {"updates": len(updates)}}

    if stage == "patch":
        dialogue = project.workdir / "compiled" / _safe_name(project.dialogue_iso_path)
        tim = project.workdir / "compiled" / _safe_name(project.font_tim_iso_path)
        report_path = project.workdir / "patch-report.json"
        result = patch_image(
            project.input_image,
            project.output_image,
            [
                Replacement(project.dialogue_iso_path, dialogue),
                Replacement(project.font_tim_iso_path, tim),
            ],
            expected_base_sha256=project.expected_input_sha256,
            report_path=report_path,
        )
        return {
            "outputs": {str(project.output_image): result["output_sha256"], str(report_path): sha256_file(report_path)},
            "summary": {"replacements": result["replacement_count"]},
        }

    if stage == "verify":
        verification = verify_image(project.output_image)
        manifest = inventory(project.output_image)
        by_path = {row["path"].upper(): row for row in manifest["files"]}
        image = Mode2Image(project.output_image)
        expected = {
            project.dialogue_iso_path.upper(): project.workdir / "compiled" / _safe_name(project.dialogue_iso_path),
            project.font_tim_iso_path.upper(): project.workdir / "compiled" / _safe_name(project.font_tim_iso_path),
        }
        payload_errors = []
        for iso_path, local_path in expected.items():
            row = by_path.get(iso_path)
            if row is None or image.read_extent(row["lba"], row["size"]) != local_path.read_bytes():
                payload_errors.append(iso_path)
        dialogue_row = by_path[project.dialogue_iso_path.upper()]
        runtime_dialogue = project.workdir / "verified-dialogue.ldp"
        runtime_dialogue.write_bytes(image.read_extent(dialogue_row["lba"], dialogue_row["size"]))
        dialogue = inspect_dialogue(runtime_dialogue)
        runtime_dialogue.unlink(missing_ok=True)
        result = {
            **verification,
            "payload_mismatches": payload_errors,
            "dialogue_roundtrip": dialogue["roundtrip_identical"],
            "passed": verification["passed"] and not payload_errors and dialogue["roundtrip_identical"],
        }
        if not result["passed"]:
            raise GunnmToolError("final image failed static verification")
        report = project.workdir / "final-verification.json"
        atomic_write_json(report, result)
        return {"outputs": {str(report): sha256_file(report)}, "summary": result}

    raise AssertionError(stage)


def run_pipeline(project: ProjectConfig, *, resume: bool = False, stop_after: str | None = None) -> dict:
    if stop_after is not None and stop_after not in STAGES:
        raise GunnmToolError(f"unknown stop stage: {stop_after}")
    _acquire(project, resume)
    state = load_state(project) if resume else {
        "schema": "gunnm-pipeline-state-v1",
        "config_sha256": _config_hash(project),
        "status": "running",
        "started_at": _now(),
        "stages": {},
    }
    state["status"] = "running"
    _write_state(project, state)
    try:
        for stage in STAGES:
            existing = state["stages"].get(stage, {})
            if resume and existing.get("status") == "completed" and _outputs_valid(existing):
                continue
            result = _run_stage(project, stage)
            state["stages"][stage] = {"status": "completed", "completed_at": _now(), **result}
            _write_state(project, state)
            if stage == stop_after:
                state["status"] = "interrupted"
                state["interrupted_after"] = stage
                _write_state(project, state)
                return state
        state["status"] = "completed"
        state["completed_at"] = _now()
        _write_state(project, state)
        _lock_path(project).unlink(missing_ok=True)
        return state
    except Exception as error:
        state["status"] = "failed"
        state["error"] = f"{type(error).__name__}: {error}"
        _write_state(project, state)
        raise
