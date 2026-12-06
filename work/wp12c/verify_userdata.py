#!/usr/bin/env python3
"""Independently verify a WP12c-2 SHNGROOT userdata image.

This verifier does not import or reuse the maker's code.  It decodes the
little-endian manifest directly from raw byte slices, checks the wire
layout and zero-filled regions, and streams every window through its own
SHA-256 implementation calls.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

BLOCK = 8 * 1024 * 1024
ONE_MIB = 1024 * 1024
IMAGE_SIZE = 9_382_658_048

EXPECTED = (
    {
        "name": "OS",
        "offset": 1_048_576,
        "size": 6_077_580_800,
        "sha256": "e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2",
    },
    {
        "name": "SystemOS",
        "offset": 6_079_643_648,
        "size": 3_303_014_400,
        "sha256": "b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f",
    },
)


def little_endian(raw: bytes) -> int:
    value = 0
    for index, byte in enumerate(raw):
        value |= byte << (8 * index)
    return value


class Checker:
    def __init__(self) -> None:
        self.failures: list[str] = []
        self.checks: list[dict[str, object]] = []

    def check(self, label: str, condition: bool, detail: str) -> bool:
        status = "PASS" if condition else "FAIL"
        self.checks.append({"check": label, "status": status, "detail": detail})
        print(f"{status}: {label}: {detail}")
        if not condition:
            self.failures.append(f"{label}: {detail}")
        return condition


def digest_range(handle, start: int, length: int) -> tuple[str, int]:
    hasher = hashlib.sha256()
    handle.seek(start)
    remaining = length
    while remaining:
        piece = handle.read(min(BLOCK, remaining))
        if not piece:
            break
        hasher.update(piece)
        remaining -= len(piece)
    return hasher.hexdigest(), length - remaining


def first_nonzero(handle, start: int, length: int) -> int | None:
    handle.seek(start)
    remaining = length
    consumed = 0
    while remaining:
        piece = handle.read(min(BLOCK, remaining))
        if not piece:
            return start + consumed
        stripped = piece.lstrip(b"\0")
        if stripped:
            return start + consumed + (len(piece) - len(stripped))
        consumed += len(piece)
        remaining -= len(piece)
    return None


def range_matches_file(image, image_offset: int, source: Path, length: int) -> bool:
    image.seek(image_offset)
    remaining = length
    with source.open("rb", buffering=0) as other:
        while remaining:
            wanted = min(BLOCK, remaining)
            left = image.read(wanted)
            right = other.read(wanted)
            if left != right:
                return False
            remaining -= len(left)
    return True


def verify(image_path: Path, os_raw: Path | None, systemos_raw: Path | None) -> int:
    checker = Checker()
    if not image_path.is_file():
        print(f"FAIL: image exists: {image_path} is not a file")
        return 1

    actual_size = image_path.stat().st_size
    checker.check(
        "total file size",
        actual_size == IMAGE_SIZE,
        f"got {actual_size}, expected {IMAGE_SIZE}",
    )

    with image_path.open("rb", buffering=0) as image:
        header = image.read(4096)
        checker.check("manifest read", len(header) == 4096, f"got {len(header)} bytes")
        if len(header) != 4096:
            return 1

        checker.check("manifest magic", header[0:8] == b"SHNGROOT", repr(header[0:8]))
        version = little_endian(header[8:12])
        count = little_endian(header[12:16])
        image_bytes = little_endian(header[16:24])
        checker.check("manifest version", version == 1, f"got {version}, expected 1")
        checker.check("manifest entry count", count == 2, f"got {count}, expected 2")
        checker.check(
            "manifest image_bytes",
            image_bytes == IMAGE_SIZE,
            f"got {image_bytes}, expected {IMAGE_SIZE}",
        )
        checker.check(
            "manifest image_bytes equals file size",
            image_bytes == actual_size,
            f"manifest {image_bytes}, file {actual_size}",
        )

        calculated_field = hashlib.sha256(header[:4064]).hexdigest()
        stored_field = header[4064:4096].hex()
        checker.check(
            "manifest hash field",
            stored_field == calculated_field,
            f"stored {stored_field}, calculated {calculated_field}",
        )
        manifest_sha256 = hashlib.sha256(header).hexdigest()
        print(f"INFO: manifest_sha256: {manifest_sha256}")
        print(f"INFO: manifest hash field: {stored_field}")

        entries = []
        if count == 2:
            for index in range(count):
                base = 24 + index * 128
                entry = header[base : base + 128]
                raw_name = entry[0:32]
                nul = raw_name.find(b"\0")
                name = raw_name[:nul].decode("ascii") if nul >= 0 else "<unterminated>"
                entries.append(
                    {
                        "index": index,
                        "name": name,
                        "raw_name": raw_name,
                        "name_padding_zero": nul >= 0
                        and not any(raw_name[nul:]),
                        "offset": little_endian(entry[32:40]),
                        "size": little_endian(entry[40:48]),
                        "block_size": little_endian(entry[48:52]),
                        "flags": little_endian(entry[52:56]),
                        "sha256": entry[56:88].hex(),
                        "reserved_zero": not any(entry[88:128]),
                    }
                )

        checker.check("parsed entry count", len(entries) == 2, f"got {len(entries)}")
        for entry, expected in zip(entries, EXPECTED):
            label = f"entry {entry['index']} ({expected['name']})"
            checker.check(
                f"{label} name",
                entry["name"] == expected["name"],
                f"got {entry['name']!r}, expected {expected['name']!r}",
            )
            checker.check(
                f"{label} name NUL padding",
                bool(entry["name_padding_zero"]),
                "bytes after the first NUL must all be zero",
            )
            checker.check(
                f"{label} offset",
                entry["offset"] == expected["offset"],
                f"got {entry['offset']}, expected {expected['offset']}",
            )
            checker.check(
                f"{label} size (raw value)",
                entry["size"] == expected["size"],
                f"got {entry['size']}, expected {expected['size']}",
            )
            checker.check(
                f"{label} block_size",
                entry["block_size"] == 512,
                f"got {entry['block_size']}, expected 512",
            )
            checker.check(
                f"{label} flags",
                entry["flags"] == 1,
                f"got {entry['flags']}, expected 1",
            )
            checker.check(
                f"{label} manifest SHA-256 field",
                entry["sha256"] == expected["sha256"],
                f"got {entry['sha256']}, expected {expected['sha256']}",
            )
            checker.check(
                f"{label} reserved bytes",
                bool(entry["reserved_zero"]),
                "40 reserved bytes must all be zero",
            )
            checker.check(
                f"{label} offset alignment",
                entry["offset"] % ONE_MIB == 0 and entry["offset"] % 4096 == 0,
                f"offset {entry['offset']} must be 1 MiB and 4096-byte aligned",
            )
            checker.check(
                f"{label} size alignment",
                entry["size"] % 512 == 0,
                f"size {entry['size']} must be 512-byte aligned",
            )

        if len(entries) == 2:
            unused_start = 24 + 2 * 128
            checker.check(
                "unused manifest bytes before hash field",
                not any(header[unused_start:4064]),
                f"bytes {unused_start}..4063 must all be zero",
            )
            padded_ranges = []
            for entry in entries:
                padded_size = (entry["size"] + 4095) // 4096 * 4096
                padded_ranges.append((entry["offset"], entry["offset"] + padded_size))
            overlap = (
                padded_ranges[0][0] < padded_ranges[1][1]
                and padded_ranges[1][0] < padded_ranges[0][1]
            )
            checker.check(
                "window overlap (4096-padded ranges)",
                not overlap,
                f"ranges are {padded_ranges}",
            )
            checker.check(
                "last window ends at image_bytes",
                entries[-1]["offset"] + entries[-1]["size"] == image_bytes,
                f"end {entries[-1]['offset'] + entries[-1]['size']}, image_bytes {image_bytes}",
            )

            bad = first_nonzero(image, 4096, ONE_MIB - 4096)
            checker.check(
                "manifest 1 MiB padding is zero",
                bad is None,
                "all zero" if bad is None else f"first nonzero at {bad}",
            )
            gap_start = entries[0]["offset"] + entries[0]["size"]
            gap_end = entries[1]["offset"]
            bad = first_nonzero(image, gap_start, gap_end - gap_start)
            checker.check(
                "OS-to-SystemOS alignment gap is zero",
                bad is None,
                f"gap {gap_start}..{gap_end - 1} all zero"
                if bad is None
                else f"first nonzero at {bad}",
            )

            source_paths = (os_raw, systemos_raw)
            for entry, expected, source in zip(entries, EXPECTED, source_paths):
                observed, read_count = digest_range(image, entry["offset"], entry["size"])
                checker.check(
                    f"{expected['name']} streamed byte count",
                    read_count == expected["size"],
                    f"got {read_count}, expected {expected['size']}",
                )
                checker.check(
                    f"{expected['name']} streamed SHA-256 vs pinned value",
                    observed == expected["sha256"],
                    f"got {observed}, expected {expected['sha256']}",
                )
                checker.check(
                    f"{expected['name']} streamed SHA-256 vs manifest field",
                    observed == entry["sha256"],
                    f"streamed {observed}, manifest {entry['sha256']}",
                )
                if source is not None:
                    checker.check(
                        f"{expected['name']} byte-for-byte source comparison",
                        source.is_file()
                        and source.stat().st_size == expected["size"]
                        and range_matches_file(
                            image, entry["offset"], source, expected["size"]
                        ),
                        f"source {source}",
                    )

        image_sha256, image_read = digest_range(image, 0, actual_size)
        checker.check(
            "whole image streamed read",
            image_read == actual_size,
            f"read {image_read} of {actual_size} bytes",
        )
        print(f"INFO: image_sha256: {image_sha256}")

    summary = {
        "image": str(image_path),
        "checks": checker.checks,
        "failures": checker.failures,
        "result": "PASS" if not checker.failures else "FAIL",
    }
    print("SUMMARY_JSON=" + json.dumps(summary, indent=2))
    return 0 if not checker.failures else 1


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="userdata image to verify")
    parser.add_argument("--os", type=Path, help="optional decoded OS raw for byte comparison")
    parser.add_argument(
        "--systemos", type=Path, help="optional SystemOS raw for byte comparison"
    )
    args = parser.parse_args(argv)
    if bool(args.os) != bool(args.systemos):
        parser.error("--os and --systemos must be supplied together")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    return verify(args.image, args.os, args.systemos)


if __name__ == "__main__":
    raise SystemExit(main())
