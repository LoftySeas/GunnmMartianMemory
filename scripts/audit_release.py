#!/usr/bin/env python3
from __future__ import annotations

import argparse
import io
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gunnm_mm.boundary import content_errors  # noqa: E402
from gunnm_mm.synthetic import build_project  # noqa: E402


FORBIDDEN_RELEASE_SUFFIXES = {
    ".bps", ".bin", ".cue", ".iso", ".img", ".chd", ".ldp", ".edp", ".spb",
    ".tim", ".knj", ".sav", ".state", ".db", ".sqlite", ".exe", ".dll",
}


def safe_member(name: str) -> str:
    normalized = PurePosixPath(name.replace("\\", "/")).as_posix()
    if normalized.startswith("/") or normalized.startswith("../") or "/../" in normalized:
        raise ValueError(f"unsafe archive member: {name}")
    return normalized


def members(path: Path) -> list[tuple[str, bytes]]:
    if path.suffix == ".whl" or path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            return [(safe_member(info.filename), archive.read(info)) for info in archive.infolist() if not info.is_dir()]
    if path.name.endswith(".tar.gz"):
        with tarfile.open(path, "r:gz") as archive:
            rows = []
            for info in archive.getmembers():
                if not info.isfile():
                    continue
                stream = archive.extractfile(info)
                if stream is None:
                    raise ValueError(f"could not read archive member: {info.name}")
                rows.append((safe_member(info.name), stream.read()))
            return rows
    raise ValueError(f"unsupported release artifact: {path.name}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    artifacts = sorted(path for path in args.directory.iterdir() if path.suffix in {".whl", ".zip", ".gz"})
    if not artifacts:
        print("Release audit failed: no archives found.")
        return 1
    with tempfile.TemporaryDirectory(prefix="gunnm-release-reference-") as temporary:
        reference_root = Path(temporary) / "synthetic-fixture"
        build_project(reference_root)
        synthetic = {
            "input/synthetic.bin": (reference_root / "input/synthetic.bin").read_bytes(),
            "input/synthetic.cue": (reference_root / "input/synthetic.cue").read_bytes(),
        }
        errors = []
        for artifact in artifacts:
            is_fixture = "synthetic-fixture" in artifact.name
            seen_synthetic = set()
            try:
                rows = members(artifact)
            except (OSError, ValueError, tarfile.TarError, zipfile.BadZipFile) as error:
                errors.append(f"{artifact.name}: {error}")
                continue
            for name, data in rows:
                if name.endswith("/input/synthetic.bin") or name == "input/synthetic.bin":
                    relative = "input/synthetic.bin"
                elif name.endswith("/input/synthetic.cue") or name == "input/synthetic.cue":
                    relative = "input/synthetic.cue"
                else:
                    relative = name
                suffix = PurePosixPath(name).suffix.lower()
                if suffix in FORBIDDEN_RELEASE_SUFFIXES:
                    expected = synthetic.get(relative) if is_fixture else None
                    if expected is None or data != expected:
                        errors.append(f"{artifact.name}:{name}: forbidden or non-deterministic binary")
                    else:
                        seen_synthetic.add(relative)
                    continue
                for error in content_errors(name, data):
                    errors.append(f"{artifact.name}:{name}: {error}")
            if is_fixture and seen_synthetic != set(synthetic):
                errors.append(f"{artifact.name}: synthetic BIN/CUE pair is incomplete")
        if errors:
            print("Release audit failed:")
            for error in errors:
                print(f"- {error}")
            return 1
    print(f"Release audit passed: {len(artifacts)} archives.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
