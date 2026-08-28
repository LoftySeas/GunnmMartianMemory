from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .disc import Replacement, extract_files, inventory, patch_image, verify_image
from .errors import GunnmToolError
from .font import extract_glyph, inject_glyph, inspect_font, validate_font
from .pipeline import load_state, pipeline_plan, run_pipeline
from .project import PROJECT_TEMPLATE, ProjectConfig, doctor
from .text import export_language, import_language, inspect_dialogue, sign_language, validate_language
from .util import atomic_write_json


def _print(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _project(value: str) -> ProjectConfig:
    return ProjectConfig.load(Path(value))


def _replacement(value: str, mode: str) -> Replacement:
    iso_path, separator, source = value.partition("=")
    if not separator or not iso_path.startswith("/") or not source:
        raise argparse.ArgumentTypeError("replacement must use /ISO/PATH=local-file")
    return Replacement(iso_path, Path(source).resolve(), mode)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gunnm-mm")
    parser.add_argument("--version", action="version", version="gunnm-mm 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)

    doctor_parser = commands.add_parser("doctor", help="check a local project and its locked inputs")
    doctor_parser.add_argument("--project", default="gunnm-project.toml")

    disc = commands.add_parser("disc", help="inspect and patch raw Mode2/2352 images").add_subparsers(dest="disc_command", required=True)
    inspect = disc.add_parser("inspect")
    inspect.add_argument("image", type=Path)
    inspect.add_argument("--output", type=Path)
    extract = disc.add_parser("extract")
    extract.add_argument("image", type=Path)
    extract.add_argument("--output-dir", type=Path, required=True)
    extract.add_argument("--include", action="append", required=True)
    patch = disc.add_parser("patch")
    patch.add_argument("base", type=Path)
    patch.add_argument("output", type=Path)
    patch.add_argument("--replace", action="append", default=[])
    patch.add_argument("--relocate", action="append", default=[])
    patch.add_argument("--expected-base-sha256")
    patch.add_argument("--report", type=Path, required=True)
    verify = disc.add_parser("verify")
    verify.add_argument("image", type=Path)
    verify.add_argument("--output", type=Path)

    text = commands.add_parser("text", help="inspect and compile dialogue containers").add_subparsers(dest="text_command", required=True)
    text_inspect = text.add_parser("inspect")
    text_inspect.add_argument("input", type=Path)
    text_export = text.add_parser("export")
    text_export.add_argument("input", type=Path)
    text_export.add_argument("output", type=Path)
    text_export.add_argument("--locale", required=True)
    text_export.add_argument("--container-key")
    text_import = text.add_parser("import")
    text_import.add_argument("input", type=Path)
    text_import.add_argument("language", type=Path)
    text_import.add_argument("output", type=Path)
    text_import.add_argument("--character-map", type=Path)
    text_validate = text.add_parser("validate")
    text_validate.add_argument("input", type=Path)
    text_validate.add_argument("language", type=Path)
    text_sign = text.add_parser("sign")
    text_sign.add_argument("language", type=Path)
    text_sign.add_argument("output", type=Path)

    font = commands.add_parser("font", help="inspect and edit 13x13 TIM/KNJ fonts").add_subparsers(dest="font_command", required=True)
    font_inspect = font.add_parser("inspect")
    font_inspect.add_argument("knj", type=Path)
    font_inspect.add_argument("tim", type=Path)
    font_extract = font.add_parser("extract")
    font_extract.add_argument("knj", type=Path)
    font_extract.add_argument("tim", type=Path)
    font_extract.add_argument("code")
    font_extract.add_argument("output", type=Path)
    font_inject = font.add_parser("inject")
    font_inject.add_argument("knj", type=Path)
    font_inject.add_argument("tim", type=Path)
    font_inject.add_argument("code")
    font_inject.add_argument("bitmap", type=Path)
    font_inject.add_argument("output", type=Path)
    font_validate = font.add_parser("validate")
    font_validate.add_argument("knj", type=Path)
    font_validate.add_argument("tim", type=Path)
    font_validate.add_argument("--character-map", type=Path)

    pipeline = commands.add_parser("pipeline", help="run the deterministic static pipeline").add_subparsers(dest="pipeline_command", required=True)
    init = pipeline.add_parser("init")
    init.add_argument("directory", type=Path, nargs="?", default=Path.cwd())
    for name in ("plan", "run", "resume", "status"):
        sub = pipeline.add_parser(name)
        sub.add_argument("--project", default="gunnm-project.toml")
        if name == "run":
            sub.add_argument("--stop-after", choices=("inspect", "extract", "compile-text", "compile-font", "patch", "verify"))
    return parser


def _run(args: argparse.Namespace) -> object:
    if args.command == "doctor":
        return doctor(Path(args.project))
    if args.command == "disc":
        if args.disc_command == "inspect":
            result = inventory(args.image)
            if args.output:
                atomic_write_json(args.output, result)
            return result
        if args.disc_command == "extract":
            return extract_files(args.image, args.output_dir, args.include)
        if args.disc_command == "patch":
            replacements = [*(_replacement(value, "fixed") for value in args.replace), *(_replacement(value, "relocate") for value in args.relocate)]
            return patch_image(
                args.base,
                args.output,
                replacements,
                expected_base_sha256=args.expected_base_sha256,
                report_path=args.report,
            )
        if args.disc_command == "verify":
            result = verify_image(args.image)
            if args.output:
                atomic_write_json(args.output, result)
            return result
    if args.command == "text":
        if args.text_command == "inspect":
            return inspect_dialogue(args.input)
        if args.text_command == "export":
            rows = export_language(args.input, args.output, args.locale, args.container_key)
            return {"schema": "gunnm-language-export-v1", "rows": len(rows), "output": str(args.output)}
        if args.text_command == "import":
            return import_language(args.input, args.language, args.output, args.character_map)
        if args.text_command == "validate":
            return validate_language(args.input, args.language)
        if args.text_command == "sign":
            return sign_language(args.language, args.output)
    if args.command == "font":
        if args.font_command == "inspect":
            return inspect_font(args.knj, args.tim)
        if args.font_command == "extract":
            return extract_glyph(args.knj, args.tim, args.code, args.output)
        if args.font_command == "inject":
            return inject_glyph(args.knj, args.tim, args.code, args.bitmap, args.output)
        if args.font_command == "validate":
            return validate_font(args.knj, args.tim, args.character_map)
    if args.command == "pipeline":
        if args.pipeline_command == "init":
            directory = args.directory.resolve()
            directory.mkdir(parents=True, exist_ok=True)
            config = directory / "gunnm-project.toml"
            if config.exists():
                raise GunnmToolError(f"project already exists: {config}")
            config.write_text(PROJECT_TEMPLATE, encoding="utf-8")
            return {"schema": "gunnm-project-init-v1", "project": str(config)}
        project = _project(args.project)
        if args.pipeline_command == "plan":
            return pipeline_plan(project)
        if args.pipeline_command == "run":
            return run_pipeline(project, stop_after=args.stop_after)
        if args.pipeline_command == "resume":
            return run_pipeline(project, resume=True)
        if args.pipeline_command == "status":
            return load_state(project)
    raise AssertionError(args)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        result = _run(parser.parse_args(argv))
        _print(result)
        if isinstance(result, dict) and result.get("passed") is False:
            return 1
        return 0
    except (GunnmToolError, OSError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": type(error).__name__, "message": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
