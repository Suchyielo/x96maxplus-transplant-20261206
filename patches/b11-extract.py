import os, sys, zipfile, shutil, hashlib, time

IPSW = r"D:\caogao\ipsw\iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw"
OUT = r"D:\caogao\wp12c2"
os.makedirs(OUT, exist_ok=True)

def sha256_file(path, chunk=8*1024*1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

with zipfile.ZipFile(IPSW) as z:
    for name in ("044-76034-038.dmg", "044-76040-038.dmg"):
        info = z.getinfo(name)
        dst = os.path.join(OUT, os.path.basename(name))
        print("extracting %s size=%d comp=%d type=%d -> %s" % (name, info.file_size, info.compress_size, info.compress_type, dst), flush=True)
        t0 = time.time()
        with z.open(info, "r") as src, open(dst, "wb") as out:
            shutil.copyfileobj(src, out, length=8*1024*1024)
        print("  done %.1fs  size=%d" % (time.time()-t0, os.path.getsize(dst)), flush=True)

# rename SystemOS dmg to sysos.raw (it is the bare APFS container)
sysos_dmg = os.path.join(OUT, "044-76034-038.dmg")
sysos_raw = os.path.join(OUT, "sysos.raw")
os.replace(sysos_dmg, sysos_raw)
print("sysos.raw size:", os.path.getsize(sysos_raw), flush=True)
print("sysos.raw sha256:", sha256_file(sysos_raw), flush=True)
print("os dmg size:", os.path.getsize(os.path.join(OUT, "044-76040-038.dmg")), flush=True)
