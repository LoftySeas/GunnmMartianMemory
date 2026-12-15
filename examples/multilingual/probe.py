"""Build and read back two-entry language fixtures, using only synthetic data."""
import argparse
import json
import re
import struct
import tempfile
import unicodedata
from html import escape
from pathlib import Path
from zipfile import ZipFile

from gunnm_mm.delta import apply, package
from gunnm_mm.disc import Mode2Image, inventory
from gunnm_mm.errors import GunnmToolError
from gunnm_mm.font import Tim4Bpp
from gunnm_mm.pipeline import run_pipeline
from gunnm_mm.project import ProjectConfig, doctor
from gunnm_mm.synthetic import build_project
from gunnm_mm.text import (DialogueBlock, compile_tagged_text, control_signature,
                           load_character_mapping, validate_language)
from gunnm_mm.util import sha256_file

HERE = Path(__file__).resolve().parent
CODES = (0x8140, 0x8141, 0x8142, 0x8143)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def bitmap(rows):
    check(len(rows) == 11 and all(re.fullmatch(r"[.#]{11}", row) for row in rows),
          "Draw an 11x11 mask using # and .")
    padded = ["." * 13] + ["." + row + "." for row in rows] + ["." * 13]
    return [[pixel == "#" for pixel in row] for row in padded]


def prepare(root, locale, case):
    check(re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", locale), "Use a short locale tag")
    folder = root / "locales" / locale
    folder.mkdir()
    glyphs = case["glyphs"]
    check(1 <= len(glyphs) <= len(CODES), "This fixture has four slots")
    mapping = {ch: f"{code:04X}" for ch, code in zip(glyphs, CODES)}
    check(all(len(ch) == 1 and not ch.isascii() for ch in glyphs), "Use single non-ASCII characters")
    lines = case["lines"]
    check(isinstance(lines, list) and len(lines) == 2 and all(isinstance(line, str) for line in lines),
          "Provide exactly two lines")
    check(all(unicodedata.normalize("NFC", line) == line for line in lines), "Use NFC text")
    check({ch for line in lines for ch in line if not ch.isascii()} == set(mapping),
          "Map exactly the non-ASCII characters used in the two lines")
    save(folder / "map.json", {"characters": {ch: {"code": code} for ch, code in mapping.items()}})
    updates = []
    for ch, code in mapping.items():
        save(folder / f"{code}.json", {"bitmap": bitmap(glyphs[ch])})
        updates.append({"code": code, "bitmap": f"{code}.json"})
    save(folder / "font-updates.json", {"schema": "gunnm-font-updates-v1", "updates": updates})

    template = root / "locales/x-orbit/dialogue.jsonl"
    rows = [json.loads(line) for line in template.read_text(encoding="utf-8").splitlines()]
    for row, line in zip(rows, lines, strict=True):
        check(control_signature(line) == row["control_signature"], "Keep the original control tokens")
        row.update(locale=locale, target=line)
    (folder / "dialogue.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    config = (root / "gunnm-project.x-orbit.toml").read_text(encoding="utf-8")
    path = root / f"gunnm-project.{locale}.toml"
    path.write_text(config.replace("x-orbit", locale).replace(
        'character_map = ""', f'character_map = "locales/{locale}/map.json"'), encoding="utf-8")
    diagnosis = doctor(path)
    check(diagnosis["passed"], diagnosis["checks"])
    return ProjectConfig.load(path), mapping, rows


def verify(root, locale, case, base_hash):
    project, mapping, rows = prepare(root, locale, case)
    check(run_pipeline(project)["status"] == "completed", "Build failed")
    target_hash = sha256_file(project.output_image)
    dest = root / "patches" / locale
    manifest = package(project.input_image, project.output_image, dest, "probe", base_hash, target_hash)
    with ZipFile(dest / "probe.zip") as archive:
        for name in ("manifest.json", "probe.bps"):
            archive.extract(name, dest / "test")
    restored = apply(project.input_image, dest / "test/probe.bps")
    check(sha256_file(restored) == target_hash, "Patched image differs from build")
    check(sha256_file(project.input_image) == base_hash, "Base was modified")

    image = Mode2Image(restored)
    files = {r["path"]: image.read_extent(r["lba"], r["size"]) for r in inventory(restored)["files"]}
    codes = struct.unpack("<4H", files["/FONT.KNJ"])
    check(codes == CODES, "Unexpected KNJ table")
    font = Tim4Bpp.parse(files["/FONT.TIM"])
    glyphs = []
    for ch, code in mapping.items():
        pixels = font.extract_glyph(codes.index(int(code, 16)))
        check(pixels == bitmap(case["glyphs"][ch]), f"Pixel mismatch for {ch}")
        glyphs.append(dict(char=ch, code=code, pixels=["".join("#" if p else "." for p in r) for r in pixels]))
    entries = DialogueBlock.locate(files["/DIALOG.LDP"]).entries
    records = []
    for index, (row, entry) in enumerate(zip(rows, entries, strict=True), 1):
        raw = row["target"].replace("-{br}-", "br")
        expected = b"".join(ch.encode("ascii") if ch.isascii() else bytes.fromhex(mapping[ch]) for ch in raw)
        check(entry.metadata == index and entry.payload == expected, "Wrong entry, text or control bytes")
        records.append(dict(key=row["key"], text=row["target"], payload_hex=entry.payload.hex(" ")))
    return dict(locale=locale, target_sha256=target_hash, patch_sha256=manifest["patch_sha256"],
                zip_roundtrip=True, lines=records, glyphs=glyphs)


def negative_tests(root):
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch)
        bad_map = folder / "map.json"
        save(bad_map, {"characters": {"Ñ": {"code": "8140"}, "Í": {"code": "8140"}}})
        for operation, fragment in [(lambda: load_character_mapping(bad_map), "duplicate mapped code"),
                                    (lambda: compile_tagged_text("N\u0303", {"Ñ": b"\x81\x40"}), "no mapping")]:
            try:
                operation()
            except GunnmToolError as exc:
                check(fragment in str(exc), str(exc))
            else:
                raise ValueError(f"Expected rejection: {fragment}")
        source = root / "input/synthetic.bin"
        ldp = folder / "DIALOG.LDP"
        item = next(r for r in inventory(source)["files"] if r["path"] == "/DIALOG.LDP")
        ldp.write_bytes(Mode2Image(source).read_extent(item["lba"], item["size"]))
        template = (root / "locales/x-orbit/dialogue.jsonl").read_text(encoding="utf-8")
        edited = folder / "bad.jsonl"
        edited.write_text(template.replace("-{br}-", ""), encoding="utf-8")
        result = validate_language(ldp, edited)
        check(not result["passed"] and any("control signature mismatch" in err for err in result["errors"]),
              "Missing control token passed validation")
    return ["duplicate_code", "unmapped_combining_tilde", "missing_br_with_original_signature"]


def build(root, cases):
    build_project(root)
    base = sha256_file(root / "input/synthetic.bin")
    rejected = negative_tests(root)
    results = [verify(root, locale, case, base) for locale, case in cases.items()]
    check(results and len({r["target_sha256"] for r in results}) == len(results),
          "Provide at least one case and make language outputs distinct")
    return dict(scope="synthetic-only", base_sha256=base, rejected=rejected, results=results)


def preview(data):
    html = ['''<!doctype html><html lang="zh-Hans"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>字形回读 · Glyph readback</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:32px 16px;max-width:780px;color:#152e36;
background:#f5f5ee;font:16px/1.6 system-ui,sans-serif}header,article,footer{padding:0 12px}
small{color:#146458;font-weight:bold;letter-spacing:.06em}h1,h2{line-height:1.25;margin:8px 0}
article{background:white;margin:20px 0;padding:20px;border-radius:14px;border:1px solid #d5ddd6}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(116px,100%),1fr));gap:10px}
figure{background:#eaf3ef;margin:0;padding:12px 0 8px;text-align:center;border-radius:6px}
svg{display:block;width:91px;max-width:100%;margin:0 auto 6px;fill:#174b45}
code{overflow-wrap:anywhere;font-size:.94em}p{margin:10px 0}footer{font-size:.92em}
</style><header><small>GUNNM · SYNTHETIC DATA ONLY</small>
<h1>字形回读 <span lang="en">Glyph readback</span></h1>
<p>以下点阵从应用补丁后的模拟数据中读出。每格 13 × 13 像素，放大显示。未运行游戏。</p>
<p lang="en">Each 13 × 13 mask was read from a patched synthetic image. These are enlarged test glyphs.
In-game layout and readability remain untested.</p></header>''']
    for result in data["results"]:
        html.append(f'<article><small>ZIP → BPS → BIN · SHA-256 ✓</small><h2>{escape(result["locale"])}</h2><section>')
        for g in result["glyphs"]:
            path = "".join(f"M{x} {y}h1v1h-1z" for y, row in enumerate(g["pixels"])
                           for x, ch in enumerate(row) if ch == "#")
            html.append(f'<figure><svg viewBox="0 0 13 13" shape-rendering="crispEdges" aria-hidden="true">'
                        f'<path d="{path}"/></svg><figcaption>{escape(g["char"])} · '
                        f'<code>{g["code"]}</code></figcaption></figure>')
        html.append("</section>")
        for row in result["lines"]:
            html.append(f'<p><code>{escape(row["key"])}</code> &nbsp; <b>{escape(row["text"])}</b>'
                        f'<br><code>{row["payload_hex"]}</code></p>')
        html.append(f'<details><summary>SHA-256</summary><code>BIN {result["target_sha256"]}<br>'
                    f'BPS {result["patch_sha256"]}</code></details></article>')
    html.append('''<footer>每种语言独立构建，测试码位仅用于样例。真实项目须另查可用码位。样例中的
<code>-{br}-</code> 写为 <code>62 72</code>。
<p lang="en">Each locale has its own font with four test slots. Check code availability
on your own target. In this fixture <code>-{br}-</code> compiles to <code>62 72</code>.</p></footer></html>''')
    return "\n".join(html)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=HERE / "cases.json")
    parser.add_argument("--keep", type=Path, help="Create a new directory for the generated project")
    parser.add_argument("--check", action="store_true", help="Compare against the bundled reference")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        if args.keep:
            root = args.keep.resolve()
            root.mkdir(parents=True, exist_ok=False)
        result = build(root, cases)
        if args.check:
            expected = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
            check(result == expected, "Output differs from the reference")
        if args.keep:
            save(root / "results.json", result)
            (root / "report.html").write_text(preview(result), encoding="utf-8")
        for row in result["results"]:
            print(f"{row['locale']}: {len(row['lines'])} entries, {len(row['glyphs'])} masks, "
                  f"ZIP round trip OK, SHA-256 {row['target_sha256']}")
        print(f"{len(result['rejected'])} negative controls rejected. Synthetic only.")


if __name__ == "__main__":
    main()
