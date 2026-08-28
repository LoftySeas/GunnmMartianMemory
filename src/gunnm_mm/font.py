from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from pathlib import Path

from .errors import GunnmToolError
from .util import atomic_write_bytes, atomic_write_json, sha256_bytes


GLYPH_SIZE = 13
GLYPHS_PER_CELL = 4
CELL_COLUMNS = 19


@dataclass
class Tim4Bpp:
    prefix: bytes
    pixels: bytearray
    suffix: bytes
    word_width: int
    height: int

    @property
    def pixel_width(self) -> int:
        return self.word_width * 4

    @classmethod
    def parse(cls, raw: bytes) -> "Tim4Bpp":
        if len(raw) < 20 or struct.unpack_from("<I", raw, 0)[0] != 0x10:
            raise GunnmToolError("input is not a PlayStation TIM")
        flags = struct.unpack_from("<I", raw, 4)[0]
        if flags != 0x08:
            raise GunnmToolError(f"expected 4bpp TIM with CLUT, got flags 0x{flags:08X}")
        clut_length = struct.unpack_from("<I", raw, 8)[0]
        image_offset = 8 + clut_length
        if image_offset + 12 > len(raw):
            raise GunnmToolError("TIM CLUT block exceeds input")
        image_length = struct.unpack_from("<I", raw, image_offset)[0]
        word_width, height = struct.unpack_from("<HH", raw, image_offset + 8)
        pixel_offset = image_offset + 12
        pixel_length = word_width * 2 * height
        if image_length != pixel_length + 12 or pixel_offset + pixel_length > len(raw):
            raise GunnmToolError("TIM image dimensions do not match its payload")
        end = pixel_offset + pixel_length
        return cls(raw[:pixel_offset], bytearray(raw[pixel_offset:end]), raw[end:], word_width, height)

    def serialize(self) -> bytes:
        return self.prefix + bytes(self.pixels) + self.suffix

    def glyph_capacity(self) -> int:
        return CELL_COLUMNS * (self.height // GLYPH_SIZE) * GLYPHS_PER_CELL

    def _nibble(self, x: int, y: int) -> tuple[int, int]:
        if not (0 <= x < self.pixel_width and 0 <= y < self.height):
            raise GunnmToolError("pixel is outside TIM image")
        return y * self.word_width * 2 + x // 2, 4 * (x & 1)

    def extract_glyph(self, index: int) -> list[list[bool]]:
        if not 0 <= index < self.glyph_capacity():
            raise GunnmToolError(f"glyph index {index} is outside capacity {self.glyph_capacity()}")
        cell, plane = divmod(index, GLYPHS_PER_CELL)
        origin_x = (cell % CELL_COLUMNS) * GLYPH_SIZE
        origin_y = (cell // CELL_COLUMNS) * GLYPH_SIZE
        bit = 1 << plane
        rows = []
        for y in range(GLYPH_SIZE):
            row = []
            for x in range(GLYPH_SIZE):
                byte_index, shift = self._nibble(origin_x + x, origin_y + y)
                row.append(bool(((self.pixels[byte_index] >> shift) & 0x0F) & bit))
            rows.append(row)
        return rows

    def inject_glyph(self, index: int, bitmap: list[list[bool]]) -> None:
        if len(bitmap) != GLYPH_SIZE or any(len(row) != GLYPH_SIZE for row in bitmap):
            raise GunnmToolError("glyph bitmap must be exactly 13x13")
        if not 0 <= index < self.glyph_capacity():
            raise GunnmToolError(f"glyph index {index} is outside capacity {self.glyph_capacity()}")
        cell, plane = divmod(index, GLYPHS_PER_CELL)
        origin_x = (cell % CELL_COLUMNS) * GLYPH_SIZE
        origin_y = (cell // CELL_COLUMNS) * GLYPH_SIZE
        mask = 1 << plane
        for y, row in enumerate(bitmap):
            for x, enabled in enumerate(row):
                byte_index, shift = self._nibble(origin_x + x, origin_y + y)
                nibble = (self.pixels[byte_index] >> shift) & 0x0F
                nibble = nibble | mask if enabled else nibble & ~mask
                self.pixels[byte_index] = (self.pixels[byte_index] & ~(0x0F << shift)) | (nibble << shift)


def read_codes(path: Path) -> tuple[bytes, list[int]]:
    raw = path.read_bytes()
    if len(raw) % 2:
        raise GunnmToolError("KNJ byte length must be even")
    return raw, list(struct.unpack(f"<{len(raw) // 2}H", raw))


def parse_code(value: str | int) -> int:
    if isinstance(value, int):
        code = value
    else:
        code = int(value.removeprefix("0x").removeprefix("0X"), 16)
    if not 0 <= code <= 0xFFFF:
        raise GunnmToolError("font code must fit in 16 bits")
    return code


def find_code(codes: list[int], code: int) -> int:
    try:
        return codes.index(code)
    except ValueError as error:
        raise GunnmToolError(f"code 0x{code:04X} is not present in the KNJ table") from error


def bitmap_record(bitmap: list[list[bool]]) -> dict:
    return {
        "width": GLYPH_SIZE,
        "height": GLYPH_SIZE,
        "set_pixels": sum(sum(row) for row in bitmap),
        "bitmap": bitmap,
        "ascii_art": ["".join("##" if pixel else ".." for pixel in row) for row in bitmap],
    }


def inspect_font(knj_path: Path, tim_path: Path) -> dict:
    knj_raw, codes = read_codes(knj_path)
    tim_raw = tim_path.read_bytes()
    tim = Tim4Bpp.parse(tim_raw)
    nonzero = [code for code in codes if code]
    duplicates = sorted({code for code in nonzero if nonzero.count(code) > 1})
    return {
        "schema": "gunnm-font-inspection-v1",
        "knj_bytes": len(knj_raw),
        "knj_words": len(codes),
        "nonzero_codes": len(nonzero),
        "duplicate_codes": [f"{code:04X}" for code in duplicates],
        "tim_bytes": len(tim_raw),
        "pixel_width": tim.pixel_width,
        "pixel_height": tim.height,
        "glyph_capacity": tim.glyph_capacity(),
        "unused_slots": tim.glyph_capacity() - len(nonzero),
        "knj_sha256": sha256_bytes(knj_raw),
        "tim_sha256": sha256_bytes(tim_raw),
        "tim_roundtrip_identical": tim.serialize() == tim_raw,
        "passed": not duplicates and len(codes) <= tim.glyph_capacity(),
    }


def extract_glyph(knj_path: Path, tim_path: Path, code_value: str | int, output: Path) -> dict:
    _raw, codes = read_codes(knj_path)
    tim = Tim4Bpp.parse(tim_path.read_bytes())
    code = parse_code(code_value)
    index = find_code(codes, code)
    result = {"schema": "gunnm-glyph-v1", "code": f"{code:04X}", "index": index, **bitmap_record(tim.extract_glyph(index))}
    atomic_write_json(output, result)
    return result


def inject_glyph(
    knj_path: Path,
    tim_path: Path,
    code_value: str | int,
    bitmap_path: Path,
    output: Path,
) -> dict:
    _raw, codes = read_codes(knj_path)
    tim_raw = tim_path.read_bytes()
    tim = Tim4Bpp.parse(tim_raw)
    code = parse_code(code_value)
    index = find_code(codes, code)
    document = json.loads(bitmap_path.read_text(encoding="utf-8"))
    bitmap = document.get("bitmap")
    if not isinstance(bitmap, list):
        raise GunnmToolError("glyph JSON must contain a bitmap array")
    tim.inject_glyph(index, bitmap)
    if tim.extract_glyph(index) != bitmap:
        raise GunnmToolError("glyph injection did not round-trip")
    rebuilt = tim.serialize()
    atomic_write_bytes(output, rebuilt)
    return {
        "schema": "gunnm-glyph-injection-v1",
        "code": f"{code:04X}",
        "index": index,
        "source_sha256": sha256_bytes(tim_raw),
        "output_sha256": sha256_bytes(rebuilt),
    }


def validate_font(knj_path: Path, tim_path: Path, character_map: Path | None = None) -> dict:
    result = inspect_font(knj_path, tim_path)
    errors = []
    if not result["tim_roundtrip_identical"]:
        errors.append("TIM parse/serialize round-trip changed bytes")
    if result["duplicate_codes"]:
        errors.append("KNJ contains duplicate nonzero codes")
    if result["knj_words"] > result["glyph_capacity"]:
        errors.append("KNJ has more slots than the TIM atlas")
    if character_map:
        document = json.loads(character_map.read_text(encoding="utf-8"))
        required = {parse_code(row["code"]) for row in document.get("characters", {}).values()}
        _raw, codes = read_codes(knj_path)
        missing = sorted(required - set(codes))
        errors.extend(f"mapped code is absent from KNJ: {code:04X}" for code in missing)
    return {**result, "errors": errors, "passed": not errors}

