# notes/53 WP12c-2 清单定数：两窗口完整 sha256 与 board.toml [root] 待填值

> 用途：WP12c-2 镜像制作与 WP12c-3 board.toml [root] 填写的
> 定数表。销账 notes/54「还未核」两项（两窗口 sha256、
> os_image_sha256 口径）与 notes/49 待办 4 的一半（制作输入
> 齐备；D 盘空间仍待开工时 agent 实报）。
> 2026-12-02 早，第十七轮（kernel12）构建等待期间由 Muse
> 在本机 IPSW 副本上算出；未动 lingling、未动盒子。

## 结论（先行）

- OS 窗口 sha256 = `e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2`
- SystemOS 窗口 sha256 = `b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f`
- 两值即 userdata.py 清单条目的 sha256（只覆盖 raw 的 size
  个字节），也是 board.toml `[root]` 里 `os_image_sha256` /
  `systemos_image_sha256` 该填的值（口径见 §3）。
- 清单表（notes/54 的数不变，只补全 sha256）：

| 窗口 | offset | size（raw） | sha256 |
|---|---|---|---|
| OS | 1,048,576 / 0x100000 | 6,077,580,800 / 0x16A408600 | e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2 |
| SystemOS | 6,079,643,648 / 0x16A600000 | 3,303,014,400 / 0xC4E00000 | b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f |

- image_bytes = 9,382,658,048 / 0x22F400000（不变）。

## 1. 验算方法与互证

- 命令（2026-12-02 07:2x，Asia/Shanghai，本机）：
  `cd work/wp12c/os-uuid && sha256sum os.raw 044-76034-038.dmg 044-76040-038.dmg`
- 结果与 OS-UUID-RESULT.md §2 记录的截断值逐字相符：
  - os.raw 6,077,580,800 B：`e5634d04…a9a4f2` 全值如上（截断
    前缀 e5634d04、后缀 a9a4f2 均合）。
  - 044-76034-038.dmg 3,303,014,400 B（即 SystemOS 裸容器，
    文件即 raw）：`b4908cde…70414f` 全值如上。
  - 044-76040-038.dmg 5,157,406,069 B：`3f99b859c9728379110b66657c7b15285bcb1925ad8b5726542e2cdcf8b1028d`，
    与记录 `3f99b859…1028d` 相符（附带复核，非清单输入）。
- 注意：os.raw 是 decode_os.py 从 044-76040-038.dmg 流式解码
  的产物（udif chunk 表 + lzfse，逐 chunk 验长度）；本次只
  对已落盘的 os.raw 算哈希，未重跑解码。lingling 侧 WP12c-2
  制作时须对它自己解出的 raw 重算一次，两值逐字相同才算
  跨主机复核通过——本表的值是「待复核的预期值」，不是
  lingling 侧的实测值。

## 2. userdata.py 全文复读（定稿 notes/54 的语义）

- 读完 `~/workspace/tvbox/src/UniXNU/scripts/unixnu/userdata.py`
  全文（266 行）。与 notes/54 一致，无修正：
  - 清单头 4096 B：`SHNGROOT` + u32 version + u32 count +
    u64 image_bytes；每窗口 128 B 条目
    `{name[32], offset u64, size u64, block_size u32, flags u32,
    sha256[32], reserved 40}`；字节 4064 处为头 0..4063 的
    SHA-256。窗口 block_size 512、flags 1（只读块设备）。
  - version 无对象时为 1，有对象时为 2；本轮无对象 → 1。
  - `size = image_size(dmg)`（raw 盘尺寸）；`cursor` 从 1 MiB
    起，每窗后 1 MiB 对齐；`total = cursor` 记 image_bytes；
    摘要与写入都只对 `size` 个字节（`done != size` 即报错）。
  - 报告（userdata-root.json）：`image_bytes`、
    `image_sha256`（**整张 userdata 镜像**的哈希，制作后才
    有）、`manifest_sha256`（头 4096 B 的哈希）、每窗
    `offset/size/sha256`、`userdata_bytes`（分区容量）、
    `flash_command`（fastboot，**不适用**我方写卡流程，
    仅作报告字段）。
  - 容量门：`total > capacity` 即报错；capacity 取自
    board.toml `[userdata]` 的 first_lba/last_lba × lba_bytes
    （默认 4096）——我方 board.toml 目前**无 [userdata] 节**
    （见 §4），制作前须补分区几何，否则制作器在 capacity
    一步就报错。

## 3. os_image_sha256 口径已定（销账 OS-UUID-RESULT.md §5）

- `scripts/unixnu/kernel.py:60-67`：board.toml `[root]` 的
  `os_image_sha256` → 环境变量 `UNIXNU_ROOT_OS_SHA256`，
  注释明言是「the root images of the OS: volume UUIDs and
  image digests the kernel and the storage builder check」。
- 该 digest 与 userdata.py 每窗日志的 sha256 同源（raw 镜像
  的 size 字节摘要），**不是** userdata 整图的
  `image_sha256`。所以：
  - `os_image_sha256 = e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2`
  - `systemos_image_sha256 = b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f`
- profile.toml `[root]` 只有 `os_volume_uuid`
  （`04769D26-2CA0-4825-B443-E2E5F88300F2`，与 E0068 实测逐字
  同）；kernel.py 读的是 **board.toml** `[root]`，不是
  profile 的——两处不要混填。

## 4. board.toml [root] 待填值（全文照抄，尚未写入文件）

- 现状（2026-12-02 早实查）：`src/UniXNU-x96maxplus/board.toml`
  共 105 行，**无 `[root]` 节、无 `[userdata]` 节**。
- 待填（WP12c-3 任务书或制作任务书里写；本轮不直接改文件，
  免得本地仓库与 lingling 侧共享副本脱节）：

```toml
[root]
os_volume_uuid = "04769D26-2CA0-4825-B443-E2E5F88300F2"
systemos_volume_uuid = "8846FE78-2910-4297-AF97-D59BB6F8FC16"
os_image_sha256 = "e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2"
systemos_image_sha256 = "b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f"
```

- UUID 全大写与 profile.toml 原文一致；sha256 全小写
  （sha256sum 输出原样）。
- `[userdata]` 节另待定：first_lba/last_lba 取卡上 userdata
  分区的实际 GPT 几何（制作任务书里由 agent 按卡实报），
  本篇不手填。

## 还未核

- lingling 侧重算的两窗口 sha256（须与本表逐字同；不同即
  停手查解码差异）。
- userdata 整图 `image_sha256` 与 `manifest_sha256`（制作后
  才有）。
- D 盘空间（notes/49 待办 4）：IPSW 6.8 GB + raw 约 9.4 GB +
  成品 8.74 GiB，开工时由 agent 先报。
- 本篇未核对 board.toml 其余 105 行内容，只查了 [root] /
  [userdata] 节的有无。
