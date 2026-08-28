"""Generate a deterministic, fictional Mode2/2352 project for tutorials and tests."""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

from .disc import RAW_SECTOR_SIZE, USER_DATA_SIZE, make_mode2_form1_sector, write_cue
from .font import CELL_COLUMNS, GLYPH_SIZE
from .text import DialogueBlock, DialogueEntry, control_signature
from .util import atomic_write_json, atomic_write_text, dump_jsonl, sha256_bytes, sha256_file


SECTOR_COUNT = 24
ROOT_LBA = 20
DIALOGUE_LBA = 21
KNJ_LBA = 22
TIM_LBA = 23


def _both_endian(value: int, width: int) -> bytes:
    return value.to_bytes(width, "little") + value.to_bytes(width, "big")


def _directory_record(name: bytes, lba: int, size: int, *, directory: bool = False) -> bytes:
    padding = b"\0" if len(name) % 2 == 0 else b""
    length = 33 + len(name) + len(padding)
    record = bytearray(length)
    record[0] = length
    record[2:10] = _both_endian(lba, 4)
    record[10:18] = _both_endian(size, 4)
    record[18:25] = bytes((126, 1, 1, 0, 0, 0, 0))
    record[25] = 2 if directory else 0
    record[28:32] = _both_endian(1, 2)
    record[32] = len(name)
    record[33 : 33 + len(name)] = name
    return bytes(record)


def _dialogue() -> bytes:
    payloads = (b"SIGNALbrSTABLE", b"ORBIT LOCKED")
    entries = []
    for metadata, payload in enumerate(payloads, 1):
        padding = bytes(-(4 + len(payload) + 2) % 4)
        entries.append(DialogueEntry(metadata, payload, b"\x0A\x0A" + padding))
    return DialogueBlock(b"", entries, b"", len(entries), [b"", b""]).repack(USER_DATA_SIZE)


def _knj() -> bytes:
    return struct.pack("<4H", 0x8140, 0x8141, 0x8142, 0x8143)


def _tim() -> bytes:
    word_width = 62
    height = GLYPH_SIZE
    clut = struct.pack("<IHHHH", 44, 0, 0, 16, 1) + bytes(32)
    pixels = bytes(word_width * 2 * height)
    image = struct.pack("<IHHHH", len(pixels) + 12, 0, 0, word_width, height) + pixels
    return struct.pack("<II", 0x10, 0x08) + clut + image


def _pvd() -> bytes:
    data = bytearray(USER_DATA_SIZE)
    data[:7] = b"\x01CD001\x01"
    data[8:40] = b"FICTIONAL".ljust(32)
    data[40:72] = b"GUNNM_SYNTHETIC".ljust(32)
    data[80:88] = _both_endian(SECTOR_COUNT, 4)
    data[120:124] = _both_endian(1, 2)
    data[124:128] = _both_endian(1, 2)
    data[128:132] = _both_endian(USER_DATA_SIZE, 2)
    root = _directory_record(b"\x00", ROOT_LBA, USER_DATA_SIZE, directory=True)
    data[156 : 156 + len(root)] = root
    return bytes(data)


def _root(dialogue: bytes, knj: bytes, tim: bytes) -> bytes:
    records = [
        _directory_record(b"\x00", ROOT_LBA, USER_DATA_SIZE, directory=True),
        _directory_record(b"\x01", ROOT_LBA, USER_DATA_SIZE, directory=True),
        _directory_record(b"DIALOG.LDP;1", DIALOGUE_LBA, len(dialogue)),
        _directory_record(b"FONT.KNJ;1", KNJ_LBA, len(knj)),
        _directory_record(b"FONT.TIM;1", TIM_LBA, len(tim)),
    ]
    data = b"".join(records)
    return data + bytes(USER_DATA_SIZE - len(data))


def _glyph() -> list[list[bool]]:
    bitmap = []
    center = GLYPH_SIZE // 2
    for y in range(GLYPH_SIZE):
        row = []
        for x in range(GLYPH_SIZE):
            distance = abs(x - center) + abs(y - center)
            row.append(distance in {0, 1, 3} or x == y or x + y == GLYPH_SIZE - 1)
        bitmap.append(row)
    return bitmap


def _language_rows(locale: str, targets: tuple[str, str], dialogue: bytes) -> list[dict]:
    block = DialogueBlock.locate(dialogue)
    return [
        {
            "key": f"DIALOG.LDP|{index}",
            "source_sha256": sha256_bytes(entry.payload),
            "target": target,
            "status": "approved",
            "control_signature": control_signature(target),
            "locale": locale,
        }
        for index, (entry, target) in enumerate(zip(block.entries, targets, strict=True), 1)
    ]


def build_project(root: Path) -> dict:
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    input_dir = root / "input"
    input_dir.mkdir(exist_ok=True)
    dialogue = _dialogue()
    knj = _knj()
    tim = _tim()
    user_sectors = {16: _pvd(), 17: b"\xFFCD001\x01" + bytes(USER_DATA_SIZE - 7), 20: _root(dialogue, knj, tim), 21: dialogue, 22: knj, 23: tim}
    raw = b"".join(make_mode2_form1_sector(lba, user_sectors.get(lba, b"")) for lba in range(SECTOR_COUNT))
    image = input_dir / "synthetic.bin"
    image.write_bytes(raw)
    write_cue(input_dir / "synthetic.cue", image.name)

    profile_dir = root / "profiles"
    profile_dir.mkdir(exist_ok=True)
    atomic_write_json(
        profile_dir / "gunnm-martian-memory.json",
        {
            "schema": "gunnm-game-profile-v1",
            "id": "gunnm-martian-memory-synthetic",
            "disc": {"sector_format": "MODE2/2352", "user_data_offset": 24, "user_data_size": 2048},
            "dialogue": {"container": "sector-aligned-ldp", "alignment": 4},
            "font": {"format": "TIM4+KNJ", "glyph_width": 13, "glyph_height": 13, "planes_per_cell": 4, "cell_columns": CELL_COLUMNS},
            "contains_game_text": False,
        },
    )
    glyph = root / "glyph-star.json"
    atomic_write_json(glyph, {"schema": "gunnm-glyph-v1", "bitmap": _glyph(), "fictional": True})
    locales = {
        "x-orbit": ("ORBIT-{br}-READY", "SIGNAL LOCKED"),
        "x-relay": ("RELAY-{br}-CLEAR", "BEACON LOCKED"),
    }
    for locale, targets in locales.items():
        directory = root / "locales" / locale
        directory.mkdir(parents=True, exist_ok=True)
        atomic_write_json(
            directory / "manifest.json",
            {"schema": "gunnm-language-pack-v1", "locale": locale, "profile": "gunnm-martian-memory-synthetic", "fictional": True},
        )
        atomic_write_text(directory / "dialogue.jsonl", dump_jsonl(_language_rows(locale, targets, dialogue)))
        atomic_write_text(
            directory / "system-ui.jsonl",
            dump_jsonl([{"key": "SYNTHETIC_UI|1", "source_sha256": sha256_bytes(b"RETURN"), "target": "RETURN", "status": "approved", "control_signature": control_signature(""), "locale": locale}]),
        )
        atomic_write_json(directory / "glossary.json", {"schema": "gunnm-glossary-v1", "locale": locale, "terms": [{"source": "ORBIT", "selected": targets[0].split("-")[0], "status": "approved"}]})
        atomic_write_json(directory / "font-updates.json", {"schema": "gunnm-font-updates-v1", "updates": [{"code": "8140", "bitmap": "../../glyph-star.json"}]})

    image_hash = sha256_file(image)
    for locale in locales:
        config = f'''schema_version = 1
profile = "profiles/gunnm-martian-memory.json"
input_image = "input/synthetic.bin"
expected_input_sha256 = "{image_hash}"
workdir = ".gunnm-work-{locale}"
output_image = "dist/synthetic-{locale}.bin"
locale = "{locale}"

[files]
dialogue = "/DIALOG.LDP"
font_knj = "/FONT.KNJ"
font_tim = "/FONT.TIM"

[language]
dialogue = "locales/{locale}/dialogue.jsonl"
font_updates = "locales/{locale}/font-updates.json"
character_map = ""
'''
        atomic_write_text(root / f"gunnm-project.{locale}.toml", config)
    atomic_write_text(root / "gunnm-project.toml", (root / "gunnm-project.x-orbit.toml").read_text(encoding="utf-8"))
    result = {
        "schema": "gunnm-synthetic-project-v1",
        "fictional": True,
        "root": ".",
        "image": "input/synthetic.bin",
        "image_sha256": image_hash,
        "sector_count": len(raw) // RAW_SECTOR_SIZE,
        "locales": sorted(locales),
    }
    atomic_write_json(root / "synthetic-manifest.json", result)
    return result


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1:
        print("usage: python -m gunnm_mm.synthetic OUTPUT_DIRECTORY", file=sys.stderr)
        return 2
    print(json.dumps(build_project(Path(arguments[0])), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
