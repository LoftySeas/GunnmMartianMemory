from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path

from .errors import GunnmToolError
from .util import atomic_write_bytes, atomic_write_text, dump_jsonl, load_jsonl, sha256_bytes


SECTOR_SIZE = 2048
TAG_RE = re.compile(r"-\{(.*?)\}-", re.DOTALL)
STATUS_VALUES = {"untranslated", "draft", "reviewed", "approved"}


@dataclass
class DialogueEntry:
    metadata: int
    payload: bytes
    trailer: bytes

    @classmethod
    def parse(cls, raw: bytes) -> "DialogueEntry":
        if len(raw) < 8:
            raise GunnmToolError("dialogue entry is too short")
        terminator = raw.find(b"\x0A\x0A", 4)
        if terminator < 0:
            raise GunnmToolError("dialogue entry has no double-line-feed terminator")
        return cls(struct.unpack_from("<I", raw, 0)[0], raw[4:terminator], raw[terminator:])

    def serialize(self) -> bytes:
        return struct.pack("<I", self.metadata) + self.payload + self.trailer


@dataclass
class DialogueBlock:
    prefix: bytes
    entries: list[DialogueEntry]
    padding: bytes
    secondary_count: int
    gaps: list[bytes]

    @classmethod
    def locate(cls, raw: bytes) -> "DialogueBlock":
        candidates = []
        for start in range(0, len(raw), SECTOR_SIZE):
            remaining = len(raw) - start
            if remaining < 20:
                continue
            total, _maximum, count_a, count_b = struct.unpack_from("<IIHH", raw, start)
            if not (0 < count_a < 4096 and 0 < count_b < 4096):
                continue
            header_size = 12 + count_a * 8
            if not header_size <= total <= remaining:
                continue
            pairs = [struct.unpack_from("<II", raw, start + 12 + index * 8) for index in range(count_a)]
            cursor = header_size
            gaps = []
            valid = True
            for offset, size in pairs:
                gap = raw[start + cursor : start + offset]
                if (
                    offset < cursor
                    or size < 8
                    or size % 4
                    or offset + size > total
                    or any(gap)
                    or (gap and offset % SECTOR_SIZE)
                ):
                    valid = False
                    break
                gaps.append(gap)
                cursor = offset + size
            if not valid or cursor != total:
                continue
            try:
                entries = [DialogueEntry.parse(raw[start + offset : start + offset + size]) for offset, size in pairs]
            except GunnmToolError:
                continue
            padding = raw[start + total :]
            if any(padding):
                continue
            candidates.append(cls(raw[:start], entries, padding, count_b, gaps))
        if not candidates:
            raise GunnmToolError("no sector-aligned Gunnm dialogue block was found")
        return candidates[-1]

    def serialize(self) -> bytes:
        encoded = [entry.serialize() for entry in self.entries]
        if any(len(entry) % 4 for entry in encoded):
            raise GunnmToolError("dialogue entries must be four-byte aligned")
        header_size = 12 + len(encoded) * 8
        offsets = []
        cursor = header_size
        body = bytearray()
        for gap, entry in zip(self.gaps, encoded, strict=True):
            body.extend(gap)
            cursor += len(gap)
            offsets.append((cursor, len(entry)))
            body.extend(entry)
            cursor += len(entry)
        maximum = max(map(len, encoded), default=0)
        header = struct.pack("<IIHH", cursor, maximum, len(encoded), self.secondary_count)
        table = b"".join(struct.pack("<II", *pair) for pair in offsets)
        return self.prefix + header + table + bytes(body) + self.padding

    def repack(self, target_size: int) -> bytes:
        encoded = [entry.serialize() for entry in self.entries]
        header_size = 12 + len(encoded) * 8
        offsets = []
        body = bytearray()
        cursor = header_size
        for entry in encoded:
            if len(entry) % 4:
                raise GunnmToolError("dialogue entries must be four-byte aligned")
            if (cursor % SECTOR_SIZE) + len(entry) > SECTOR_SIZE:
                aligned = (cursor + SECTOR_SIZE - 1) // SECTOR_SIZE * SECTOR_SIZE
                body.extend(bytes(aligned - cursor))
                cursor = aligned
            offsets.append((cursor, len(entry)))
            body.extend(entry)
            cursor += len(entry)
        maximum = max(map(len, encoded), default=0)
        header = struct.pack("<IIHH", cursor, maximum, len(encoded), self.secondary_count)
        table = b"".join(struct.pack("<II", *pair) for pair in offsets)
        rebuilt = self.prefix + header + table + bytes(body)
        if len(rebuilt) > target_size:
            raise GunnmToolError(f"repacked dialogue exceeds its fixed extent by {len(rebuilt) - target_size} bytes")
        return rebuilt + bytes(target_size - len(rebuilt))


def decode_payload(payload: bytes) -> str | None:
    try:
        return payload.decode("shift_jis")
    except UnicodeDecodeError:
        return None


def load_character_mapping(path: Path | None) -> dict[str, bytes]:
    if path is None:
        return {}
    document = json.loads(path.read_text(encoding="utf-8"))
    characters = document.get("characters")
    if not isinstance(characters, dict):
        raise GunnmToolError("character map must contain a characters object")
    mapping: dict[str, bytes] = {}
    codes: set[bytes] = set()
    for character, row in characters.items():
        if not isinstance(character, str) or len(character) != 1 or not isinstance(row, dict):
            raise GunnmToolError("each character-map row must map one code point to an object")
        try:
            code = bytes.fromhex(str(row["code"]))
        except (KeyError, ValueError) as error:
            raise GunnmToolError(f"invalid mapped code for {character!r}") from error
        if len(code) != 2:
            raise GunnmToolError(f"mapped code for {character!r} must be two bytes")
        if code in codes:
            raise GunnmToolError(f"duplicate mapped code: {code.hex().upper()}")
        mapping[character] = code
        codes.add(code)
    return mapping


def _encode_visible(text: str, mapping: dict[str, bytes]) -> bytes:
    output = bytearray()
    plain: list[str] = []

    def flush() -> None:
        if plain:
            try:
                output.extend("".join(plain).encode("shift_jis"))
            except UnicodeEncodeError as error:
                raise GunnmToolError(f"character is not Shift-JIS and has no mapping: {error.object[error.start:error.end]!r}") from error
            plain.clear()

    for character in text.replace("\r", "").replace("\n", ""):
        replacement = mapping.get(character)
        if replacement is None:
            plain.append(character)
        else:
            flush()
            output.extend(replacement)
    flush()
    return bytes(output)


def compile_tagged_text(text: str, mapping: dict[str, bytes]) -> bytes:
    """Compile the public `-{...}-` representation into runtime bytes.

    `BL*` layout annotations are omitted except for the literal `BL1601`
    command. Other tag bodies are emitted without their readability wrapper.
    """
    output = bytearray()
    cursor = 0
    for match in TAG_RE.finditer(text):
        output.extend(_encode_visible(text[cursor : match.start()], mapping))
        tag = match.group(1)
        if not tag.upper().startswith("BL") or tag.upper() == "BL1601":
            output.extend(_encode_visible(tag, mapping))
        cursor = match.end()
    output.extend(_encode_visible(text[cursor:], mapping))
    return bytes(output)


def control_tokens(tagged: str) -> list[str]:
    return [match.group(1) for match in TAG_RE.finditer(tagged)]


def control_signature(tagged: str) -> str:
    serialized = json.dumps(control_tokens(tagged), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def inspect_dialogue(path: Path) -> dict:
    raw = path.read_bytes()
    block = DialogueBlock.locate(raw)
    rebuilt = block.serialize()
    return {
        "schema": "gunnm-dialogue-inspection-v1",
        "path": str(path.resolve()),
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "entry_count": len(block.entries),
        "roundtrip_identical": rebuilt == raw,
        "entries": [
            {
                "entry": index,
                "metadata": entry.metadata,
                "payload_sha256": sha256_bytes(entry.payload),
                "decoded_shift_jis": decode_payload(entry.payload),
            }
            for index, entry in enumerate(block.entries, 1)
        ],
    }


def export_language(path: Path, output: Path, locale: str, container_key: str | None = None) -> list[dict]:
    block = DialogueBlock.locate(path.read_bytes())
    key = container_key or path.name.upper()
    rows = []
    for index, entry in enumerate(block.entries, 1):
        source = decode_payload(entry.payload)
        rows.append(
            {
                "key": f"{key}|{index}",
                "source_sha256": sha256_bytes(entry.payload),
                "source_text": source,
                "target": "",
                "status": "untranslated",
                "control_signature": control_signature(""),
                "locale": locale,
            }
        )
    atomic_write_text(output, dump_jsonl(rows))
    return rows


def validate_language(path: Path, language_path: Path) -> dict:
    block = DialogueBlock.locate(path.read_bytes())
    rows = load_jsonl(language_path)
    by_key = {row.get("key"): row for row in rows}
    errors = []
    if len(by_key) != len(rows):
        errors.append("language file contains duplicate keys")
    container_candidates = {str(key).rsplit("|", 1)[0] for key in by_key if isinstance(key, str) and "|" in key}
    if len(container_candidates) != 1:
        errors.append("language file must contain exactly one container key")
        container = ""
    else:
        container = next(iter(container_candidates))
    for index, entry in enumerate(block.entries, 1):
        key = f"{container}|{index}"
        row = by_key.get(key)
        if row is None:
            errors.append(f"missing key: {key}")
            continue
        if row.get("source_sha256") != sha256_bytes(entry.payload):
            errors.append(f"source hash mismatch: {key}")
        status = row.get("status")
        if status not in STATUS_VALUES:
            errors.append(f"invalid status for {key}: {status!r}")
        target = row.get("target")
        if not isinstance(target, str):
            errors.append(f"target must be text: {key}")
        elif row.get("control_signature") != control_signature(target):
            errors.append(f"control signature mismatch: {key}")
    extra = sorted(set(by_key) - {f"{container}|{index}" for index in range(1, len(block.entries) + 1)})
    errors.extend(f"unexpected key: {key}" for key in extra)
    return {
        "schema": "gunnm-language-validation-v1",
        "entry_count": len(block.entries),
        "language_rows": len(rows),
        "errors": errors,
        "passed": not errors,
    }


def sign_language(language_path: Path, output: Path) -> dict:
    rows = load_jsonl(language_path)
    seen = set()
    for index, row in enumerate(rows, 1):
        key = row.get("key")
        target = row.get("target")
        if not isinstance(key, str) or not key or key in seen:
            raise GunnmToolError(f"language row {index} has a missing or duplicate key")
        if not isinstance(target, str):
            raise GunnmToolError(f"language row {index} target must be text")
        seen.add(key)
        row["control_signature"] = control_signature(target)
    atomic_write_text(output, dump_jsonl(rows))
    return {"schema": "gunnm-language-sign-v1", "rows": len(rows), "output": str(output.resolve())}


def import_language(
    path: Path,
    language_path: Path,
    output: Path,
    character_map: Path | None = None,
) -> dict:
    raw = path.read_bytes()
    block = DialogueBlock.locate(raw)
    validation = validate_language(path, language_path)
    if not validation["passed"]:
        raise GunnmToolError("language validation failed: " + "; ".join(validation["errors"]))
    rows = load_jsonl(language_path)
    rows.sort(key=lambda row: int(str(row["key"]).rsplit("|", 1)[1]))
    mapping = load_character_mapping(character_map)
    replaced = 0
    for entry, row in zip(block.entries, rows, strict=True):
        if row["status"] == "untranslated" or not row["target"]:
            continue
        payload = compile_tagged_text(row["target"], mapping)
        padding = bytes(-(4 + len(payload) + 2) % 4)
        entry.payload = payload
        entry.trailer = b"\x0A\x0A" + padding
        replaced += 1
    rebuilt = block.repack(len(raw))
    atomic_write_bytes(output, rebuilt)
    result = {
        "schema": "gunnm-dialogue-import-v1",
        "source_sha256": sha256_bytes(raw),
        "output_sha256": sha256_bytes(rebuilt),
        "replaced_entries": replaced,
        "output_bytes": len(rebuilt),
        "roundtrip_parseable": DialogueBlock.locate(rebuilt).serialize() == rebuilt,
    }
    return result
