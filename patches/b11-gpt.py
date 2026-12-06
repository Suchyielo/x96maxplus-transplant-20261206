import struct, io, uuid

p = "/mnt/d/caogao/wp9/card-b11-head.img"
with io.open(p, "rb") as f:
    f.seek(512)
    h = f.read(512)
    sig = h[0:8]
    mylba, altlba, firstu, lastu = struct.unpack_from("<QQQQ", h, 24)
    entry_lba = struct.unpack_from("<Q", h, 72)[0]
    num = struct.unpack_from("<I", h, 80)[0]
    esz = struct.unpack_from("<I", h, 84)[0]
    dguid = uuid.UUID(bytes_le=h[56:72])
    print("signature:", sig)
    print("my_lba:", mylba)
    print("alternate_lba:", altlba)
    print("first_usable_lba:", firstu)
    print("last_usable_lba:", lastu)
    print("partition_entry_lba:", entry_lba)
    print("num_entries:", num, "entry_size:", esz)
    print("disk_guid:", dguid)
    f.seek(entry_lba * 512)
    ents = f.read(num * esz)
    for i in range(num):
        e = ents[i*esz:(i+1)*esz]
        if e[:16] == b"\x00" * 16:
            continue
        tguid = uuid.UUID(bytes_le=e[0:16])
        partguid = uuid.UUID(bytes_le=e[16:32])
        first, last, attrs = struct.unpack_from("<QQQ", e, 32)
        name = e[56:128].decode("utf-16-le", errors="replace").rstrip("\x00")
        print("entry %d: type=%s part=%s first=%d last=%d size=%d name=%r" % (i+1, tguid, partguid, first, last, (last-first+1)*512, name))
