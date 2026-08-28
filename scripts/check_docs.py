#!/usr/bin/env python3
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def markdown_files() -> list[Path]:
    return [ROOT / "README.md", ROOT / "README.zh-CN.md", *sorted((ROOT / "docs").rglob("*.md"))]


def main() -> int:
    errors = []
    english = {path.relative_to(ROOT / "docs/en") for path in (ROOT / "docs/en").rglob("*.md")}
    chinese = {path.relative_to(ROOT / "docs/zh-CN") for path in (ROOT / "docs/zh-CN").rglob("*.md")}
    for missing in sorted(english - chinese):
        errors.append(f"missing Chinese mirror: {missing.as_posix()}")
    for missing in sorted(chinese - english):
        errors.append(f"missing English mirror: {missing.as_posix()}")
    for path in markdown_files():
        text = path.read_text(encoding="utf-8")
        for raw in LINK_RE.findall(text):
            target = raw.strip().split("#", 1)[0]
            if not target or re.match(r"^[a-z]+://", target, re.IGNORECASE):
                continue
            candidate = (path.parent / target).resolve()
            if not candidate.exists():
                errors.append(f"broken link: {path.relative_to(ROOT)} -> {raw}")
    for path in sorted((ROOT / "docs/assets").glob("*.svg")):
        root = ET.parse(path).getroot()
        names = {child.tag.rsplit("}", 1)[-1] for child in root}
        if not {"title", "desc"}.issubset(names):
            errors.append(f"SVG needs title and desc: {path.relative_to(ROOT)}")
    if errors:
        print("Documentation check failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"Documentation check passed: {len(markdown_files())} Markdown files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

