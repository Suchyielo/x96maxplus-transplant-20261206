import hashlib, os, struct

a = r"D:\caogao\wp9\card-b11-head.img"
b = r"D:\caogao\wp9\b11-readback-head.img"
print("head size:", os.path.getsize(a))
print("rb   size:", os.path.getsize(b))

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda: f.read(8*1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()
print("head sha:", sha(a))
print("rb   sha:", sha(b))

# Compare 512-byte blocks, report differing block ranges (LBA numbers)
diffs=[]
with open(a,'rb') as fa, open(b,'rb') as fb:
    lba=0
    while True:
        x=fa.read(512); y=fb.read(512)
        if not x and not y: break
        if x!=y: diffs.append(lba)
        lba+=1
print("different 512B blocks:", len(diffs))
if diffs:
    # compress into ranges
    ranges=[]; s=diffs[0]; p=diffs[0]
    for v in diffs[1:]:
        if v==p+1: p=v
        else: ranges.append((s,p)); s=v; p=v
    ranges.append((s,p))
    for s,e in ranges[:40]:
        print("  LBA %d..%d (%d blocks)" % (s,e,e-s+1))
    if len(ranges)>40:
        print("  ... and %d more ranges" % (len(ranges)-40))

# Show first differing block hex around the GPT header if LBA1 differs
if 1 in diffs:
    with open(a,'rb') as fa:
        fa.seek(512); ha=fa.read(512)
    with open(b,'rb') as fb:
        fb.seek(512); hb=fb.read(512)
    print("LBA1 header differs")
    for off in range(0,128,16):
        if ha[off:off+16]!=hb[off:off+16]:
            print("  off %3d head %s rb %s" % (off, ha[off:off+16].hex(), hb[off:off+16].hex()))
