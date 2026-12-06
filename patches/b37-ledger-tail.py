#!/usr/bin/env python3
"""Print facts about the L1 ledger plus its tail, decoded from GBK."""
import hashlib
import sys
from pathlib import Path

PATH = Path('/mnt/d/caogao/wp9/probeL1-说明.txt')
raw = PATH.read_bytes()
text = raw.decode('gbk')
lines = text.splitlines()
print('bytes   %d' % len(raw))
print('sha256  %s' % hashlib.sha256(raw).hexdigest())
print('lines   %d' % len(lines))
count = int(sys.argv[1]) if len(sys.argv) > 1 else 40
print('---- tail %d lines ----' % count)
for line in lines[-count:]:
    print(line)
