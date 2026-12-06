#!/usr/bin/env python3
"""Print the two digests the write script asserts: whole-file and the 126,877,696-byte prefix."""
import hashlib
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/d/caogao/wp9/card-b128-head.img")
data = path.read_bytes()
print("file   ", path.name, len(data), "bytes")
print("FULL   ", hashlib.sha256(data).hexdigest())
print("PREFIX ", hashlib.sha256(data[:126877696]).hexdigest())
