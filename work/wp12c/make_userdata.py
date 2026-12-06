#!/usr/bin/env python3
"""Build the WP12c-2 SHNGROOT userdata image for iPadOS 17.7.11.

The layout is the version-1, windows-only form produced by UniXNU's
``scripts/unixnu/userdata.py`` and consumed by ShengUfs ``RootLayout.h``:

* bytes 0..4095: SHNGROOT manifest;
* bytes 4096..1048575: zero padding;
* OS window at 1 MiB, containing exactly the decoded OS raw bytes;
* SystemOS window at the next 1 MiB boundary, containing exactly the
  bare SystemOS APFS-container bytes;
* each manifest ``size`` is the raw input size, not the aligned span;
* bytes 4064..4095 of the manifest are SHA-256(bytes 0..4063).

All file data is copied and hashed in bounded-size chunks.  The sparse
zero regions are established with ``truncate`` rather than by writing
zero buffers for the whole gap.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

MIB = 1 << 20
CHUNK = 8 * MIB
MANIFEST_BYTES = 4096
MANIFEST_DIGEST_OFFSET = 4064

OS_SIZE = 6_077_580_800
OS_SHA256 = "e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2"
SYSTEMOS_SIZE = 3_303_014_400
SYSTEMOS_SHA256 = "b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f"
TOTAL_SIZE = 9_382_658_048


class BuildError(RuntimeError):
    pass


def align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment


def copy_and_hash(source: Path, target, offset: int) -> tuple[int, str]:
    """Copy one input file to *offset*, returning bytes and SHA-256."""
    digest = hashlib.sha256()
    done = 0
    target.seek(offset)
    with source.open("rb", buffering=0) as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            target.write(block)
            digest.update(block)
            done += len(block)
    return done, digest.hexdigest()


def sha256_stream(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb", buffering=0) as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def check_input(path: Path, label: str, expected_size: int) -> None:
    if not path.is_file():
        raise BuildError(f"{label} input is not a file: {path}")
    actual = path.stat().st_size
    if actual != expected_size:
        raise BuildError(
            f"{label} size mismatch: got {actual}, expected {expected_size}"
        )


def build(os_raw: Path, systemos_raw: Path, output: Path) -> dict:
    check_input(os_raw, "OS", OS_SIZE)
    check_input(systemos_raw, "SystemOS", SYSTEMOS_SIZE)

    os_offset = MIB
    systemos_offset = os_offset + align_up(OS_SIZE, MIB)
    total = systemos_offset + SYSTEMOS_SIZE
    if total != TOTAL_SIZE:
        raise BuildError(f"derived total mismatch: got {total}, expected {TOTAL_SIZE}")

    output.parent.mkdir(parents=True, exist_ok=True)
    # A temporary name in the destination directory makes publication of a
    # failed build impossible and keeps the rename on one filesystem.
    temporary = output.with_name(output.name + ".tmp")
    entries: list[tuple[str, int, int, bytes]] = []

    try:
        with temporary.open("wb", buffering=0) as target:
            target.truncate(total)

            for name, source, offset, expected_size, expected_sha in (
                ("OS", os_raw, os_offset, OS_SIZE, OS_SHA256),
                (
                    "SystemOS",
                    systemos_raw,
                    systemos_offset,
                    SYSTEMOS_SIZE,
                    SYSTEMOS_SHA256,
                ),
            ):
                copied, sha256 = copy_and_hash(source, target, offset)
                if copied != expected_size:
                    raise BuildError(
                        f"{name} short copy: got {copied}, expected {expected_size}"
                    )
                if sha256 != expected_sha:
                    raise BuildError(
                        f"{name} SHA-256 mismatch: got {sha256}, expected {expected_sha}"
                    )
                entries.append((name, offset, expected_size, bytes.fromhex(sha256)))

            manifest = bytearray(MANIFEST_BYTES)
            manifest[0:8] = b"SHNGROOT"
            struct.pack_into("<IIQ", manifest, 8, 1, len(entries), total)
            for index, (name, offset, size, digest) in enumerate(entries):
                struct.pack_into(
                    "<32sQQII32s40s",
                    manifest,
                    24 + 128 * index,
                    name.encode("ascii"),
                    offset,
                    size,
                    512,
                    1,
                    digest,
                    bytes(40),
                )
            manifest[MANIFEST_DIGEST_OFFSET:MANIFEST_BYTES] = hashlib.sha256(
                bytes(manifest[:MANIFEST_DIGEST_OFFSET])
            ).digest()

            target.seek(0)
            target.write(manifest)
            target.flush()
            os.fsync(target.fileno())

        temporary.replace(output)
    except Exception:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise

    result = {
        "image": str(output),
        "image_bytes": total,
        "image_sha256": sha256_stream(output),
        "manifest_sha256": hashlib.sha256(bytes(manifest)).hexdigest(),
        "manifest_hash_field": bytes(
            manifest[MANIFEST_DIGEST_OFFSET:MANIFEST_BYTES]
        ).hex(),
        "windows": [
            {
                "name": name,
                "offset": offset,
                "size": size,
                "sha256": digest.hex(),
            }
            for name, offset, size, digest in entries
        ],
    }
    return result


def parse_args(argv: list[str]) -> argparse.Namespace:
    here = Path(__file__).resolve().parent
    project = here.parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--os",
        type=Path,
        default=here / "os-uuid" / "os.raw",
        help="decoded OS raw image (default: %(default)s)",
    )
    parser.add_argument(
        "--systemos",
        type=Path,
        default=project / "work" / "ipsw" / "sysos.dmg",
        help="bare SystemOS APFS container (default: %(default)s)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=here / "userdata.img",
        help="output userdata image (default: %(default)s)",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="optional JSON report path; the same report is always printed",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        result = build(args.os, args.systemos, args.output)
    except (BuildError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    text = json.dumps(result, indent=2) + "\n"
    if args.report:
        args.report.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
