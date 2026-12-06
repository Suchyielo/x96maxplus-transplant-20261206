#!/usr/bin/env python3
"""Micro SHNGROOT userdata image for Probe L1 (transplant notes/47 §6).

Layout (mirrors the upstream userdata format the MesonMmc layout
layer validates): 1 MiB manifest area (4096 B manifest, SHA256 of
the first 4064 bytes stored at offset 4064), then 1 MiB-aligned
windows filled with deterministic patterns so the offline FNV-1a-64
of each window's first 64 KiB can be pinned in the probe book:
  SystemOS  offset 0x100000, size 0x100000 (1 MiB)
  OS        offset 0x200000, size 0x200000 (2 MiB)
Total image 0x400000 (4 MiB). Window SHA256 fields carry the hash
of the full window content, as the upstream tooling records them.
"""
import hashlib
import json
import struct

MANIFEST_AREA = 0x100000
WINDOWS = [
    ("SystemOS", 0x100000, 0x100000),
    ("OS", 0x200000, 0x200000),
]
TOTAL = 0x400000


def fnv1a64(data: bytes) -> int:
    h = 0xCBF29CE484222325
    for b in data:
        h ^= b
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def window_bytes(name: str, size: int) -> bytes:
    # Deterministic, name-dependent pattern: blocks of the repeated
    # 64-byte line "<name>:<block index>" padded with '.'.
    out = bytearray()
    block = 0
    while len(out) < size:
        line = ("%s:%08d" % (name, block)).encode()
        line = line + b"." * (64 - len(line))
        out += line
        block += 1
    return bytes(out[:size])


def main() -> None:
    image = bytearray(TOTAL)
    report = {"windows": []}
    entries = b""
    for name, offset, size in WINDOWS:
        content = window_bytes(name, size)
        image[offset:offset + size] = content
        digest = hashlib.sha256(content).digest()
        entry = bytearray(128)
        entry[0:len(name)] = name.encode()
        struct.pack_into("<Q", entry, 32, offset)
        struct.pack_into("<Q", entry, 40, size)
        struct.pack_into("<I", entry, 48, 512)  # block_size
        struct.pack_into("<I", entry, 52, 1)    # flags: window
        entry[56:88] = digest
        entries += bytes(entry)
        report["windows"].append({
            "name": name, "offset": offset, "size": size,
            "sha256": digest.hex(),
            "head64k_fnv1a64": "0x%016x" % fnv1a64(content[:65536]),
        })
    manifest = bytearray(4096)
    manifest[0:8] = b"SHNGROOT"
    struct.pack_into("<I", manifest, 8, 1)            # version
    struct.pack_into("<I", manifest, 12, len(WINDOWS))
    struct.pack_into("<Q", manifest, 16, TOTAL)       # image_bytes
    manifest[24:24 + len(entries)] = entries
    manifest[4064:4096] = hashlib.sha256(bytes(manifest[:4064])).digest()
    image[0:4096] = manifest
    with open("micro-userdata.img", "wb") as f:
        f.write(bytes(image))
    report["image_bytes"] = TOTAL
    report["image_sha256"] = hashlib.sha256(bytes(image)).hexdigest()
    report["manifest_sha256_field"] = manifest[4064:4096].hex()
    with open("micro-userdata.json", "w") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
