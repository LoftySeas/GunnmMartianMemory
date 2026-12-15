"""Create a linear BPS delta and verify it against a second local image."""
from __future__ import annotations

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
from shutil import copyfileobj
from struct import pack, unpack
import tempfile
import zipfile
from zlib import crc32

BLOCK = 2352
CHUNK = 1024 * 1024


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def checksum(path: Path) -> int:
    value = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            value = crc32(chunk, value)
    return value


def number(n: int) -> bytes:
    if n < 0:
        raise ValueError("negative length")
    result = bytearray()
    while n >= 128:
        result.append(n & 127)
        n = (n >> 7) - 1
    result.append(n | 128)
    return bytes(result)


def read_number(stream) -> int:
    value = 0
    for shift in range(0, 64, 7):
        b = stream.read(1)
        if not b:
            raise ValueError("truncated BPS length")
        value += (b[0] & 127) << shift
        if b[0] & 128:
            return value
        value += 128 << shift
    raise ValueError("oversized BPS length")


def encode(source: Path, target: Path, patch: Path) -> None:
    """Coalesce equal ranges, refining changed sectors in small aligned blocks."""
    with source.open("rb") as old, target.open("rb") as new, patch.open("xb") as dst:
        dst.write(b"BPS1" + number(source.stat().st_size) + number(target.stat().st_size) + number(0))
        equal = 0
        literal = bytearray()

        def flush():
            nonlocal equal
            if equal:
                dst.write(number((equal - 1) << 2))
                equal = 0
            if literal:
                dst.write(number(((len(literal) - 1) << 2) | 1))
                dst.write(literal)
                literal.clear()

        for chunk in iter(lambda: new.read(BLOCK), b""):
            base = old.read(BLOCK)
            if base == chunk:
                if literal:
                    flush()
                equal += len(chunk)
                continue
            for offset in range(0, len(chunk), 16):
                part = chunk[offset:offset + 16]
                if part == base[offset:offset + 16]:
                    if literal:
                        flush()
                    equal += len(part)
                else:
                    if equal or len(literal) >= CHUNK:
                        flush()
                    literal.extend(part)
        flush()
        dst.write(pack("<II", checksum(source), checksum(target)))
    crc = checksum(patch)
    with patch.open("ab") as dst:
        dst.write(pack("<I", crc))


def decode(source: Path, patch: Path, output: Path, expected_size: int) -> None:
    """Read the SourceRead and TargetRead subset emitted by this tool."""
    end = patch.stat().st_size - 12
    with patch.open("rb") as stream, source.open("rb") as src:
        if end < 7 or stream.read(4) != b"BPS1":
            raise ValueError("invalid BPS header")
        if read_number(stream) != source.stat().st_size or read_number(stream) != expected_size:
            raise ValueError("size mismatch")
        if read_number(stream) != 0:
            raise ValueError("unexpected metadata")
        with output.open("xb") as dst:
            try:
                while stream.tell() < end:
                    action = read_number(stream)
                    kind, left = action & 3, (action >> 2) + 1
                    if kind > 1 or dst.tell() + left > expected_size:
                        raise ValueError("invalid or unsupported BPS action")
                    if kind == 0:
                        src.seek(dst.tell())
                    reader = stream if kind else src
                    while left:
                        chunk = reader.read(min(CHUNK, left))
                        if not chunk:
                            raise ValueError("truncated data")
                        dst.write(chunk)
                        left -= len(chunk)
                if dst.tell() != expected_size or stream.tell() != end:
                    raise ValueError("incorrect final length")
                dst.flush()
                if unpack("<II", stream.read(8)) != (checksum(source), checksum(output)):
                    raise ValueError("source or output CRC mismatch")
                stream.seek(0)
                crc = 0
                for chunk in iter(lambda: stream.read(CHUNK), b""):
                    crc = crc32(chunk, crc)
                if crc != 0x2144DF1C:
                    raise ValueError("patch CRC mismatch")
            except BaseException:
                dst.close()
                output.unlink(missing_ok=True)
                raise


def package(source: Path, target: Path, directory: Path, name: str,
            source_hash: str, target_hash: str) -> dict:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,80}", name):
        raise ValueError("invalid output stem")
    if digest(source) != source_hash or digest(target) != target_hash:
        raise ValueError("input SHA-256 mismatch")
    if source_hash == target_hash or min(source.stat().st_size, target.stat().st_size) == 0:
        raise ValueError("expected two distinct non-empty images")
    if target.stat().st_size > 1024**3:
        raise ValueError("target larger than 1 GiB")
    if source.stat().st_size % BLOCK or target.stat().st_size % BLOCK:
        raise ValueError("requires single-track raw 2352-byte sector images")
    directory.parent.mkdir(parents=True, exist_ok=True)
    if directory.exists():
        raise FileExistsError(directory)
    with tempfile.TemporaryDirectory(dir=directory.parent) as work:
        tmp = Path(work)
        payload = tmp / "payload"
        payload.mkdir()
        patch = payload / (name + ".bps")
        encode(source, target, patch)
        restored = tmp / "check.bin"
        decode(source, patch, restored, target.stat().st_size)
        if digest(restored) != target_hash or digest(source) != source_hash or digest(target) != target_hash:
            raise ValueError("round trip or input SHA-256 mismatch")
        info = dict(format="linear-bps-v1", source_sha256=source_hash, target_sha256=target_hash,
                    target_bytes=target.stat().st_size, patch_sha256=digest(patch), verified=True)
        (payload / "manifest.json").write_bytes((json.dumps(info, indent=2) + "\n").encode())
        (payload / (name + ".cue")).write_bytes(
            f'FILE "{name}.bin" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n'.encode())
        with zipfile.ZipFile(tmp / (name + ".zip"), "x") as archive:
            for path in sorted(payload.iterdir()):
                entry = zipfile.ZipInfo(path.name)
                entry.create_system = 3
                entry.compress_type = zipfile.ZIP_DEFLATED
                with archive.open(entry, "w") as dst, path.open("rb") as src:
                    copyfileobj(src, dst, CHUNK)
        (tmp / (name + ".zip")).rename(payload / (name + ".zip"))
        payload.rename(directory)
    return info


def apply(source: Path, patch: Path) -> Path:
    info = json.loads(patch.with_name("manifest.json").read_text("utf-8"))
    if info["format"] != "linear-bps-v1" or digest(source) != info["source_sha256"]:
        raise ValueError("wrong base or manifest")
    if digest(patch) != info["patch_sha256"]:
        raise ValueError("patch SHA-256 mismatch")
    size = info["target_bytes"]
    if type(size) is not int or not 0 < size <= 1024**3 or size % BLOCK:
        raise ValueError("invalid disc size")
    output = patch.with_suffix(".bin")
    decode(source, patch, output, size)
    if digest(output) != info["target_sha256"]:
        output.unlink()
        raise ValueError("output SHA-256 mismatch")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("source", type=Path)
    create.add_argument("target", type=Path)
    create.add_argument("directory", type=Path)
    create.add_argument("--name", default="translation")
    create.add_argument("--source-sha256", required=True)
    create.add_argument("--target-sha256", required=True)
    install = sub.add_parser("apply")
    install.add_argument("source", type=Path)
    install.add_argument("patch", type=Path)
    args = parser.parse_args()
    if args.command == "create":
        print(json.dumps(package(args.source, args.target, args.directory, args.name,
                                 args.source_sha256, args.target_sha256), indent=2))
    else:
        print(apply(args.source, args.patch))


if __name__ == "__main__":
    main()
