# 探针 L1b-b12 任务书：WP12c-3 阶段 2 首启（SystemOS 缓存挂载）

> 设计依据 notes/63。卡上 userdata 已由 b11 写入并验过，本轮**只换头**（LBA 0 起 128 MiB），userdata 区不得动。

## 材料
- `D:\caogao\wp9\card-b12-head.img.gz`：sha256 `51065f879de5db2f2f5c62fae537f1f9b278f4127b341449c771210cebee3180`；解压得 `card-b12-head.img` 134,217,728 B，sha256 `ac430c17aaf3bb9fc046a60269c15194c1f94354e445c738e35a2af50c772eed`（GPT 与 b11 修正版相同，p1 内为 kernel17 载荷）。
- 备 GPT 不重写（卡上已是修正版 `936fdc7e…97da`，本轮只读校验）。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前先验卡上 userdata 区全量 sha256 仍 = `fd43ee7035ce185ce4215ac93fdc006fd784a54b3b7442e21457c226cbe03093`（b11 写入原值），不符即停手报告。

## 写入与读回断言
- **只写 `card-b12-head.img` 的前 126,877,696 B（LBA 0..247807，即 GPT + p1）**。头图文件虽是 128 MiB，但其尾部 7 MiB（LBA 247808..262143）是模板卡的旧微型 userdata 残留，与卡上真 userdata 的开头重叠——整段写会覆盖真 userdata 的前 7 MiB（清单 + OS 窗开头）。此裁定由 agent 写前检出、Muse 批准（E0101）：写长以分区边界为准，不以文件长度为准。
- 读回断言：主 GPT p1 = 2048..247807 "BOOT"、p2 = 247808..18573311 "userdata"、lastUsable = 61081566；备 GPT 末块 EFI PART 且 myLBA = 61081599；p1 四件套抽验（uxboot.img sha256 `2bf8302fcb6190419997ebbc4e5e7b70cc25dfd5e8d726a1a5c0d2834909669b`）；**写后 userdata 区全量 sha256 仍 = `fd43ee70…093`**（证明头写未越界）。

## 启动与采集
- 载荷参数已内含：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`（与 b11 相同）。
- 串口 COM5 被动采集（零发送，DTR/RTS 关），盒子仅蓝色 USB 3.0 口供电。一启；采集上限 300 秒，最后一条 MMC-DIAG 后静默 120 秒即停。唯一例外：U-Boot 的 SD 识别失败回落 eMMC 进 Android 时，允许断电重上一次。
- 本轮不做回滚采集（布局未变、拔卡即回滚，b11 已证）。结束拔卡。

## 判读（分段，照实报告，日志交回）
1. 回归项：两窗 FNV（SystemOS `0xdced5d17aaa5079f`、OS `0x181cdac6e5117fb4`）、发布序与字节数（SystemOS lba=12122112 bytes=3303014400 先、OS lba=249856 bytes=6077580800 后）、`BSD root: disk3s1`、`root authorized dev=… -> 1`、`rootvp not authenticated` = 0。
2. 缓存挂载：出现 `MMC-DIAG: volume device for 8846FE78-2910-4297-AF97-D59BB6F8FC16 is …`（钩子被 cache_prepare 调用），且**无** `offline owner SystemOS mount failed` panic。
3. 点火：无 `preboot: ignition failed`、无 `Library not loaded: /usr/lib/libSystem.B.dylib`，launchd 越过 ignition。
4. 其后推进量照实记录（预期可能止于 Data 卷缺失——那是 WP12c-4 的需求证据，不是本启失败）。

## 归档与报告
- 归档 `probeL1b12.log`、`probeL1b12-meta.txt`、`l1b12-write-result.txt`（含写前/写后 userdata 哈希与各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
