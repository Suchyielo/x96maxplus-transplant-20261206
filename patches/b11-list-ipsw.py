import zipfile, sys
p = r"D:\caogao\ipsw\iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw"
with zipfile.ZipFile(p) as z:
    for info in z.infolist():
        n = info.filename
        if n.startswith("044-7603") or n.startswith("044-7604") or "Restore" in n and n.endswith(".dmg"):
            print("%-40s size=%-14d comp=%-8d compress_type=%d" % (n, info.file_size, info.compress_size, info.compress_type))
