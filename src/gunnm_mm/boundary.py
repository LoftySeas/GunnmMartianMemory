from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


TEXT_SUFFIXES = {
    ".css", ".csv", ".html", ".ini", ".js", ".json", ".jsonl", ".md", ".mjs",
    ".ps1", ".py", ".svg", ".toml", ".ts", ".tsx", ".txt", ".yaml", ".yml",
}
MEDIA_SUFFIXES = {".png", ".svg"}


@dataclass(frozen=True)
class Policy:
    root: Path
    maximum: int
    root_files: frozenset[str]
    prefixes: tuple[str, ...]
    denied_suffixes: frozenset[str]
    media: dict[str, dict]

    @classmethod
    def load(cls, root: Path) -> "Policy":
        document = tomllib.loads((root / "public-boundary.toml").read_text(encoding="utf-8"))
        if document.get("schema_version") != 1:
            raise ValueError("public-boundary.toml schema_version must be 1")
        media_rows = document.get("media", [])
        if not isinstance(media_rows, list):
            raise ValueError("media must be an array of tables")
        media = {}
        for row in media_rows:
            if not isinstance(row, dict) or not all(isinstance(row.get(key), str) for key in ("path", "sha256", "license")):
                raise ValueError("each media row needs path, sha256, and license")
            media[row["path"]] = row
        return cls(
            root=root,
            maximum=int(document["max_file_bytes"]),
            root_files=frozenset(document["root_files"]),
            prefixes=tuple(document["allowed_prefixes"]),
            denied_suffixes=frozenset(value.lower() for value in document["denied_suffixes"]),
            media=media,
        )


def _git(root: Path, *arguments: str) -> bytes:
    return subprocess.run(["git", *arguments], cwd=root, check=True, capture_output=True).stdout


def working_paths(root: Path) -> list[str]:
    raw = _git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return sorted(item.decode("utf-8") for item in raw.split(b"\0") if item)


def history_blobs(root: Path) -> list[tuple[str, str, bytes]]:
    try:
        commits = _git(root, "rev-list", "--all").decode("ascii").splitlines()
    except subprocess.CalledProcessError:
        return []
    seen: set[str] = set()
    result = []
    for commit in commits:
        raw = _git(root, "ls-tree", "-r", "-z", commit)
        for item in raw.split(b"\0"):
            if not item:
                continue
            metadata, path_bytes = item.split(b"\t", 1)
            _mode, object_type, oid = metadata.decode("ascii").split()
            if object_type != "blob" or oid in seen:
                continue
            seen.add(oid)
            result.append((commit, path_bytes.decode("utf-8"), _git(root, "cat-file", "blob", oid)))
    return result


def path_errors(path: str, data: bytes, policy: Policy) -> list[str]:
    errors = []
    normalized = PurePosixPath(path).as_posix()
    if normalized.startswith("../") or normalized.startswith("/"):
        errors.append("path escapes repository")
    if "/" not in normalized:
        if normalized not in policy.root_files:
            errors.append("root file is not allowlisted")
    elif not any(normalized.startswith(prefix) for prefix in policy.prefixes):
        errors.append("path prefix is not allowlisted")
    suffix = PurePosixPath(normalized).suffix.lower()
    if suffix in policy.denied_suffixes:
        errors.append(f"forbidden suffix: {suffix}")
    if len(data) > policy.maximum:
        errors.append(f"file exceeds {policy.maximum} bytes")
    if suffix in MEDIA_SUFFIXES:
        row = policy.media.get(normalized)
        if row is None:
            errors.append("media file has no provenance entry")
        else:
            digest = hashlib.sha256(data).hexdigest()
            if digest != row["sha256"]:
                errors.append("media hash differs from provenance entry")
    return errors


def content_errors(path: str, data: bytes) -> list[str]:
    errors = []
    suffix = PurePosixPath(path).suffix.lower()
    if data.startswith(b"MZ"):
        errors.append("Windows executable magic")
    if data.startswith((b"PK\x03\x04", b"7z\xBC\xAF\x27\x1C", b"Rar!\x1A\x07")):
        errors.append("archive magic")
    if data.startswith(b"\x89PNG\r\n\x1a\n") and suffix != ".png":
        errors.append("PNG content uses a misleading extension")
    cd_sync = b"\x00" + b"\xFF" * 10 + b"\x00"
    if len(data) >= 2352 and data.startswith(cd_sync):
        errors.append("raw CD sector magic")
    if suffix not in TEXT_SUFFIXES:
        return errors
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        errors.append("declared text file is not UTF-8")
        return errors
    sensitive_keys = (
        "source_" + "japanese_tagged",
        "english_" + "public_tagged",
        "translation_" + "tagged",
    )
    for key in sensitive_keys:
        if key in text:
            errors.append(f"private corpus field: {key}")
    patterns = (
        (re.compile(r"(?i)authorization\s*:\s*bear" + r"er\s+[A-Za-z0-9._-]{12,}"), "bearer credential"),
        (re.compile(r"(?i)(?:api[_-]?key|secret|token)\s*[=:]\s*['\"]?[A-Za-z0-9._-]{20,}"), "embedded credential"),
        (re.compile(r"(?i)[A-Z]:\\(?:Users|github)\\"), "machine-specific absolute path"),
        (re.compile(r"\bMP\d{3}(?:_\d+)?\.(?:LDP|EDP|SPB)\|\d+\b", re.IGNORECASE), "real scene-record key"),
        (re.compile("Lofty" + r"\s+Seas", re.IGNORECASE), "private workstation identity"),
    )
    for pattern, label in patterns:
        if pattern.search(text):
            errors.append(label)
    return errors


def scan(root: Path, include_history: bool = True) -> list[str]:
    root = root.resolve()
    policy = Policy.load(root)
    errors = []
    current_media = set()
    for path in working_paths(root):
        absolute = root / path
        if not absolute.is_file():
            continue
        data = absolute.read_bytes()
        if PurePosixPath(path).suffix.lower() in MEDIA_SUFFIXES:
            current_media.add(path)
        for error in [*path_errors(path, data, policy), *content_errors(path, data)]:
            errors.append(f"working:{path}: {error}")
    for missing in sorted(set(policy.media) - current_media):
        errors.append(f"working:{missing}: media provenance points to a missing file")
    if include_history:
        for commit, path, data in history_blobs(root):
            for error in [*path_errors(path, data, policy), *content_errors(path, data)]:
                errors.append(f"history:{commit[:12]}:{path}: {error}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--no-history", action="store_true")
    args = parser.parse_args(argv)
    errors = scan(args.root, include_history=not args.no_history)
    if errors:
        print("Public boundary check failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("Public boundary check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
