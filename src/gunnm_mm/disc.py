from __future__ import annotations

import fnmatch
import re
import shutil
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .errors import GunnmToolError
from .util import atomic_write_json, sha256_bytes, sha256_file


RAW_SECTOR_SIZE = 2352
USER_DATA_OFFSET = 24
USER_DATA_SIZE = 2048
SYNC = b"\x00" + b"\xFF" * 10 + b"\x00"


def _build_tables() -> tuple[list[int], list[int], list[int]]:
    forward = [0] * 256
    backward = [0] * 256
    edc_table = [0] * 256
    for value in range(256):
        doubled = (value << 1) ^ (0x11D if value & 0x80 else 0)
        forward[value] = doubled & 0xFF
        backward[(value ^ doubled) & 0xFF] = value
        edc = value
        for _ in range(8):
            edc = (edc >> 1) ^ (0xD8018001 if edc & 1 else 0)
        edc_table[value] = edc & 0xFFFFFFFF
    return forward, backward, edc_table


ECC_F, ECC_B, EDC_TABLE = _build_tables()


def compute_edc(data: bytes) -> int:
    edc = 0
    for value in data:
        edc = ((edc >> 8) ^ EDC_TABLE[(edc ^ value) & 0xFF]) & 0xFFFFFFFF
    return edc


def compute_ecc(
    source: bytearray,
    major_count: int,
    minor_count: int,
    major_mult: int,
    minor_inc: int,
) -> bytes:
    size = major_count * minor_count
    first = bytearray(major_count)
    second = bytearray(major_count)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        ecc_a = 0
        ecc_b = 0
        for _ in range(minor_count):
            value = source[index]
            index = (index + minor_inc) % size
            ecc_a ^= value
            ecc_b ^= value
            ecc_a = ECC_F[ecc_a]
        ecc_a = ECC_B[ECC_F[ecc_a] ^ ecc_b]
        first[major] = ecc_a
        second[major] = ecc_a ^ ecc_b
    return bytes(first + second)


def regenerate_mode2_form1(sector: bytearray) -> None:
    if len(sector) != RAW_SECTOR_SIZE or sector[:12] != SYNC or sector[15] != 2:
        raise GunnmToolError("sector is not raw CD-ROM Mode 2/2352")
    if sector[16:20] != sector[20:24]:
        raise GunnmToolError("Mode 2 subheader copies do not match")
    if sector[18] & 0x20:
        raise GunnmToolError("Mode 2 Form 2 sectors are not supported")
    sector[0x818:0x81C] = compute_edc(sector[0x10:0x818]).to_bytes(4, "little")
    address = bytes(sector[12:16])
    sector[12:16] = bytes(4)
    sector[0x81C:0x8C8] = compute_ecc(sector[0x0C:0x81C], 86, 24, 2, 86)
    sector[0x8C8:0x930] = compute_ecc(sector[0x0C:0x8C8], 52, 43, 86, 88)
    sector[12:16] = address


def _bcd(value: int) -> int:
    if not 0 <= value <= 99:
        raise GunnmToolError(f"BCD value outside two-digit range: {value}")
    return ((value // 10) << 4) | (value % 10)


def set_sector_address(sector: bytearray, lba: int) -> None:
    frames = lba + 150
    minute, remainder = divmod(frames, 75 * 60)
    second, frame = divmod(remainder, 75)
    sector[12:16] = bytes((_bcd(minute), _bcd(second), _bcd(frame), 2))


def make_mode2_form1_sector(lba: int, user_data: bytes = b"") -> bytes:
    if len(user_data) > USER_DATA_SIZE:
        raise GunnmToolError("sector user data exceeds 2048 bytes")
    sector = bytearray(RAW_SECTOR_SIZE)
    sector[:12] = SYNC
    set_sector_address(sector, lba)
    sector[16:24] = bytes(8)
    sector[USER_DATA_OFFSET : USER_DATA_OFFSET + len(user_data)] = user_data
    regenerate_mode2_form1(sector)
    return bytes(sector)


def verify_sector(sector: bytes) -> bool:
    if len(sector) != RAW_SECTOR_SIZE:
        return False
    expected = bytearray(sector)
    original = bytes(expected[0x818:0x930])
    try:
        regenerate_mode2_form1(expected)
    except GunnmToolError:
        return False
    return bytes(expected[0x818:0x930]) == original


def resolve_cue(path: Path) -> Path:
    text = path.read_text(encoding="utf-8-sig")
    files = re.findall(r'(?im)^\s*FILE\s+"([^"]+)"\s+BINARY\s*$', text)
    tracks = re.findall(r"(?im)^\s*TRACK\s+\d+\s+(\S+)\s*$", text)
    if len(files) != 1 or tracks != ["MODE2/2352"]:
        raise GunnmToolError("CUE must describe exactly one MODE2/2352 binary track")
    image = (path.parent / files[0]).resolve()
    if not image.is_file():
        raise GunnmToolError(f"CUE image does not exist: {image}")
    return image


def resolve_image(path: Path) -> Path:
    return resolve_cue(path) if path.suffix.lower() == ".cue" else path.resolve()


@dataclass
class Mode2Image:
    path: Path

    @property
    def sectors(self) -> int:
        size = self.path.stat().st_size
        if size % RAW_SECTOR_SIZE:
            raise GunnmToolError(f"image size is not a multiple of {RAW_SECTOR_SIZE}")
        return size // RAW_SECTOR_SIZE

    def read_sector(self, lba: int) -> bytes:
        if not 0 <= lba < self.sectors:
            raise GunnmToolError(f"LBA {lba} outside image")
        with self.path.open("rb") as stream:
            stream.seek(lba * RAW_SECTOR_SIZE)
            data = stream.read(RAW_SECTOR_SIZE)
        if len(data) != RAW_SECTOR_SIZE:
            raise GunnmToolError(f"short sector at LBA {lba}")
        return data

    def read_sector_data(self, lba: int) -> bytes:
        return self.read_sector(lba)[USER_DATA_OFFSET : USER_DATA_OFFSET + USER_DATA_SIZE]

    def read_extent(self, lba: int, size: int) -> bytes:
        if size < 0:
            raise GunnmToolError("negative extent size")
        output = bytearray()
        remaining = size
        while remaining:
            data = self.read_sector_data(lba)
            take = min(remaining, USER_DATA_SIZE)
            output.extend(data[:take])
            remaining -= take
            lba += 1
        return bytes(output)


def _record_name(record: bytes) -> str:
    length = record[32]
    raw = record[33 : 33 + length]
    if raw == b"\x00":
        return "."
    if raw == b"\x01":
        return ".."
    name = raw.decode("ascii", "strict")
    return name.rsplit(";", 1)[0]


def parse_record(data: bytes, offset: int) -> tuple[dict | None, int]:
    if offset >= len(data):
        return None, len(data)
    length = data[offset]
    if length == 0:
        return None, offset + (USER_DATA_SIZE - (offset % USER_DATA_SIZE))
    record = data[offset : offset + length]
    if len(record) != length or length < 34:
        raise GunnmToolError(f"invalid ISO9660 directory record at offset {offset}")
    lba_le = int.from_bytes(record[2:6], "little")
    lba_be = int.from_bytes(record[6:10], "big")
    size_le = int.from_bytes(record[10:14], "little")
    size_be = int.from_bytes(record[14:18], "big")
    if (lba_le, size_le) != (lba_be, size_be):
        raise GunnmToolError("ISO9660 both-endian directory fields disagree")
    return {
        "name": _record_name(record),
        "lba": lba_le,
        "size": size_le,
        "flags": record[25],
        "is_directory": bool(record[25] & 2),
        "is_multi_extent": bool(record[25] & 0x80),
    }, offset + length


def inventory(image_path: Path) -> dict:
    resolved = resolve_image(image_path)
    image = Mode2Image(resolved)
    pvd = image.read_sector_data(16)
    if pvd[:7] != b"\x01CD001\x01":
        raise GunnmToolError("ISO9660 primary volume descriptor was not found at LBA 16")
    volume_le = int.from_bytes(pvd[80:84], "little")
    volume_be = int.from_bytes(pvd[84:88], "big")
    if volume_le != volume_be or volume_le != image.sectors:
        raise GunnmToolError("PVD volume-space size does not match the raw image")
    root, _ = parse_record(pvd, 156)
    if not root or not root["is_directory"]:
        raise GunnmToolError("invalid ISO9660 root record")
    files: list[dict] = []
    directories: list[dict] = []
    visited: set[tuple[int, int]] = set()

    def walk(entry: dict, parent: str) -> None:
        key = (entry["lba"], entry["size"])
        if key in visited:
            return
        visited.add(key)
        directories.append({"path": parent or "/", "lba": entry["lba"], "size": entry["size"]})
        raw = image.read_extent(entry["lba"], entry["size"])
        offset = 0
        while offset < len(raw):
            child, offset = parse_record(raw, offset)
            if child is None or child["name"] in {".", ".."}:
                continue
            child_path = f"{parent}/{child['name']}" if parent else f"/{child['name']}"
            if child["is_directory"]:
                walk(child, child_path)
            else:
                if child["lba"] + (child["size"] + USER_DATA_SIZE - 1) // USER_DATA_SIZE > image.sectors:
                    raise GunnmToolError(f"ISO extent outside image: {child_path}")
                payload = image.read_extent(child["lba"], child["size"])
                files.append(
                    {
                        "path": child_path,
                        "lba": child["lba"],
                        "size": child["size"],
                        "sectors": (child["size"] + USER_DATA_SIZE - 1) // USER_DATA_SIZE,
                        "sha256": sha256_bytes(payload),
                        "multi_extent": child["is_multi_extent"],
                    }
                )

    walk(root, "")
    return {
        "schema": "gunnm-disc-inventory-v1",
        "image": str(resolved),
        "image_size": resolved.stat().st_size,
        "image_sha256": sha256_file(resolved),
        "raw_sectors": image.sectors,
        "volume_id": pvd[40:72].decode("ascii", "replace").rstrip(),
        "directories": sorted(directories, key=lambda row: row["path"]),
        "files": sorted(files, key=lambda row: row["path"]),
    }


def verify_image(image_path: Path) -> dict:
    resolved = resolve_image(image_path)
    image = Mode2Image(resolved)
    failures = [lba for lba in range(image.sectors) if not verify_sector(image.read_sector(lba))]
    manifest = inventory(resolved)
    return {
        "schema": "gunnm-disc-verification-v1",
        "image": str(resolved),
        "sha256": sha256_file(resolved),
        "sector_count": image.sectors,
        "edc_ecc_failures": failures,
        "iso_file_count": len(manifest["files"]),
        "passed": not failures,
    }


def extract_files(image_path: Path, output: Path, patterns: list[str]) -> dict:
    manifest = inventory(image_path)
    normalized = [pattern.upper() for pattern in patterns]
    selected = [
        row for row in manifest["files"]
        if any(fnmatch.fnmatchcase(row["path"].upper(), pattern) for pattern in normalized)
    ]
    if not selected:
        raise GunnmToolError("no ISO files matched the requested patterns")
    image = Mode2Image(Path(manifest["image"]))
    rows = []
    for row in selected:
        relative = PurePosixPath(row["path"].lstrip("/"))
        destination = output.joinpath(*relative.parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = image.read_extent(row["lba"], row["size"])
        destination.write_bytes(payload)
        rows.append({**row, "output": str(destination.resolve())})
    result = {"schema": "gunnm-extraction-v1", "image_sha256": manifest["image_sha256"], "files": rows}
    atomic_write_json(output / "extraction-manifest.json", result)
    return result


@dataclass(frozen=True)
class Replacement:
    iso_path: str
    source: Path
    mode: str = "fixed"


def _read_user_extent(stream, lba: int, size: int) -> bytes:
    output = bytearray()
    while size:
        stream.seek(lba * RAW_SECTOR_SIZE + USER_DATA_OFFSET)
        data = stream.read(USER_DATA_SIZE)
        if len(data) != USER_DATA_SIZE:
            raise GunnmToolError(f"short raw sector at LBA {lba}")
        take = min(size, USER_DATA_SIZE)
        output.extend(data[:take])
        size -= take
        lba += 1
    return bytes(output)


def _patch_directory_record(stream, manifest: dict, entry: dict, new_lba: int, new_size: int) -> dict:
    parent_path = str(PurePosixPath(entry["path"]).parent)
    if parent_path == ".":
        parent_path = "/"
    parent = {row["path"].upper(): row for row in manifest["directories"]}.get(parent_path.upper())
    if parent is None:
        raise GunnmToolError(f"parent ISO directory not found: {parent_path}")
    target = PurePosixPath(entry["path"]).name.upper()
    raw = _read_user_extent(stream, parent["lba"], parent["size"])
    matches = []
    offset = 0
    while offset < len(raw):
        length = raw[offset]
        if length == 0:
            offset += USER_DATA_SIZE - (offset % USER_DATA_SIZE)
            continue
        record = raw[offset : offset + length]
        if _record_name(record).upper() == target and int.from_bytes(record[2:6], "little") == entry["lba"]:
            matches.append(offset)
        offset += length
    if len(matches) != 1:
        raise GunnmToolError(f"expected one directory record for {entry['path']}, found {len(matches)}")
    directory_offset = matches[0]
    sector_index, in_sector = divmod(directory_offset, USER_DATA_SIZE)
    directory_lba = parent["lba"] + sector_index
    stream.seek(directory_lba * RAW_SECTOR_SIZE)
    sector = bytearray(stream.read(RAW_SECTOR_SIZE))
    if not verify_sector(sector):
        raise GunnmToolError(f"directory sector EDC/ECC failed before patch at LBA {directory_lba}")
    extent = USER_DATA_OFFSET + in_sector + 2
    sector[extent : extent + 4] = new_lba.to_bytes(4, "little")
    sector[extent + 4 : extent + 8] = new_lba.to_bytes(4, "big")
    size = USER_DATA_OFFSET + in_sector + 10
    sector[size : size + 4] = new_size.to_bytes(4, "little")
    sector[size + 4 : size + 8] = new_size.to_bytes(4, "big")
    regenerate_mode2_form1(sector)
    stream.seek(directory_lba * RAW_SECTOR_SIZE)
    stream.write(sector)
    return {"directory_lba": directory_lba, "old_lba": entry["lba"], "new_lba": new_lba}


def _patch_volume_size(stream, old_sectors: int, new_sectors: int) -> None:
    stream.seek(16 * RAW_SECTOR_SIZE)
    sector = bytearray(stream.read(RAW_SECTOR_SIZE))
    if not verify_sector(sector):
        raise GunnmToolError("PVD EDC/ECC failed before patch")
    field = USER_DATA_OFFSET + 80
    if int.from_bytes(sector[field : field + 4], "little") != old_sectors:
        raise GunnmToolError("PVD sector count did not match the base image")
    sector[field : field + 4] = new_sectors.to_bytes(4, "little")
    sector[field + 4 : field + 8] = new_sectors.to_bytes(4, "big")
    regenerate_mode2_form1(sector)
    stream.seek(16 * RAW_SECTOR_SIZE)
    stream.write(sector)


def patch_image(
    base_image: Path,
    output_image: Path,
    replacements: list[Replacement],
    *,
    expected_base_sha256: str | None = None,
    report_path: Path | None = None,
) -> dict:
    base = resolve_image(base_image)
    if expected_base_sha256 and sha256_file(base).lower() != expected_base_sha256.lower():
        raise GunnmToolError("base image SHA-256 does not match the project lock")
    if not replacements:
        raise GunnmToolError("at least one replacement is required")
    manifest = inventory(base)
    by_path = {row["path"].upper(): row for row in manifest["files"]}
    prepared = []
    for replacement in replacements:
        entry = by_path.get(replacement.iso_path.upper())
        if entry is None:
            raise GunnmToolError(f"ISO path not found: {replacement.iso_path}")
        if replacement.mode not in {"fixed", "relocate"}:
            raise GunnmToolError(f"unsupported replacement mode: {replacement.mode}")
        data = replacement.source.read_bytes()
        if replacement.mode == "fixed" and len(data) != entry["size"]:
            raise GunnmToolError(
                f"{entry['path']}: fixed replacement has {len(data)} bytes, expected {entry['size']}"
            )
        prepared.append((replacement, entry, data))

    output_image.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_image.with_name(f".{output_image.name}.partial")
    shutil.copyfile(base, temporary)
    rows = []
    try:
        with temporary.open("r+b") as stream:
            old_sectors = base.stat().st_size // RAW_SECTOR_SIZE
            append_lba = old_sectors
            for replacement, entry, data in prepared:
                target_lba = entry["lba"] if replacement.mode == "fixed" else append_lba
                count = (len(data) + USER_DATA_SIZE - 1) // USER_DATA_SIZE
                template = bytearray(Mode2Image(base).read_sector(entry["lba"]))
                if not verify_sector(template):
                    raise GunnmToolError(f"base EDC/ECC failed at LBA {entry['lba']}")
                for index in range(count):
                    if replacement.mode == "fixed":
                        stream.seek((target_lba + index) * RAW_SECTOR_SIZE)
                        sector = bytearray(stream.read(RAW_SECTOR_SIZE))
                        if not verify_sector(sector):
                            raise GunnmToolError(f"base EDC/ECC failed at LBA {target_lba + index}")
                    else:
                        sector = bytearray(template)
                        set_sector_address(sector, target_lba + index)
                        sector[USER_DATA_OFFSET : USER_DATA_OFFSET + USER_DATA_SIZE] = bytes(USER_DATA_SIZE)
                    chunk = data[index * USER_DATA_SIZE : (index + 1) * USER_DATA_SIZE]
                    sector[USER_DATA_OFFSET : USER_DATA_OFFSET + len(chunk)] = chunk
                    regenerate_mode2_form1(sector)
                    stream.seek((target_lba + index) * RAW_SECTOR_SIZE)
                    stream.write(sector)
                directory_patch = None
                if replacement.mode == "relocate":
                    directory_patch = _patch_directory_record(stream, manifest, entry, target_lba, len(data))
                    append_lba += count
                rows.append(
                    {
                        "iso_path": entry["path"],
                        "mode": replacement.mode,
                        "old_lba": entry["lba"],
                        "new_lba": target_lba,
                        "old_size": entry["size"],
                        "new_size": len(data),
                        "source_sha256": sha256_bytes(data),
                        "directory_patch": directory_patch,
                    }
                )
            if append_lba != old_sectors:
                _patch_volume_size(stream, old_sectors, append_lba)
        verification = verify_image(temporary)
        if not verification["passed"]:
            raise GunnmToolError("patched image failed EDC/ECC verification")
        output_image.unlink(missing_ok=True)
        temporary.replace(output_image)
    finally:
        temporary.unlink(missing_ok=True)
    report = {
        "schema": "gunnm-disc-patch-v1",
        "base_sha256": sha256_file(base),
        "output_sha256": sha256_file(output_image),
        "replacement_count": len(rows),
        "replacements": rows,
        "verification": verify_image(output_image),
    }
    if report_path:
        atomic_write_json(report_path, report)
    return report


def write_cue(path: Path, image_name: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'FILE "{image_name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n',
        encoding="ascii",
        newline="\r\n",
    )

