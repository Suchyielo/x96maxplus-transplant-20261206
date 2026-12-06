import sys
from collections import Counter
sys.path.insert(0, "/root/unixnu-build/UniXNU/scripts")
from unixnu import udif
p = "/mnt/d/caogao/wp12c2/044-76040-038.dmg"
im = udif.Image(p)
print("raw size (koly):", im.size)
c = Counter()
for start, length, kind, offset, stored in im.chunks:
    c[kind] += 1
print("chunk count:", sum(c.values()))
for k, v in sorted(c.items()):
    print("kind 0x%08x: %d" % (k, v))
print("first 5 chunks:")
for ch in im.chunks[:5]:
    print("  start=%d length=%d kind=0x%08x offset=%d stored=%d" % ch)
