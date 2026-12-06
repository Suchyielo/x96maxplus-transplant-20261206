# 探针 L1b-b11 任务书：WP12c-5 真根首启

> 设计依据 notes/60（含 §5 GPT 契约）；套件已组装并本地 58/58 验证（E0096）。GPT 几何已经首轮停手实测修正为 61,081,600 块版（E0097），本稿哈希均为修正版。

## 材料
- `D:\caogao\wp9\card-b11-head.img.gz`：sha256 `c55b0951e50fffed89b3df3fd8940887a9fe4bc720515fd5c5847fd0b01165a6`；解压得 `card-b11-head.img` 134,217,728 B，sha256 `ef75f75061e664d0c454d39f79d2b528c7f4e4bd9406fe3414a44e3d0820a289`（前 128 MiB：真几何 GPT + b11 载荷 p1）。
- `D:\caogao\wp9\b11-gpt-backup.bin`：16,896 B，sha256 `936fdc7e37ad18574312aaf6a16725708a4224f6f665370038fe0680e6fb97da`。
- userdata 写源 = 本机 WP12c-2 产物 `userdata.img`（9,382,658,048 B）。**写卡前先验其 sha256 必须 = `fd43ee7035ce185ce4215ac93fdc006fd784a54b3b7442e21457c226cbe03093`，不符即停手报告。**

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2（Mass Storage Device / USB / 非系统盘），不符即停。
- 实测卡总块数必须 = **61,081,600**（512 B 块；首轮停手实测值，E0097），不符即停手报告。

## 写入（三段落位，顺序不可换）
1. `card-b11-head.img` 写 LBA 0 起（128 MiB）。
2. `userdata.img` 写 LBA **247808** 起（9,382,658,048 B，至 LBA 18573311）。
3. `b11-gpt-backup.bin` 写 LBA **61081567** 起（33 块，至卡尾 61081599）。

## 写后读回断言（全过才上电）
- 主 GPT：p1 = 2048..247807 名 "BOOT"；p2 = 247808..18573311 名 "userdata"；lastUsable = 61081566。
- 备 GPT：末块为 EFI PART 头且 myLBA = 61081599。
- p1 四件套抽验：cfgload / uxcfg2 / uxdtb.img / uxboot.img 与 head 镜像内逐字合（uxboot.img sha256 `52c06e904cddc2a85e997b76f301350f40ae238802ab1fe302fd9f8ac4a43e0a`）。
- userdata 区全量回读 sha256 = `fd43ee70…093`（与写源逐字合）。

## 启动与采集
- 载荷参数已内含：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`，ADT 带 root-matching（OS 卷 UUID）。无需在串口侧做任何设置。
- 串口 COM5 被动采集（零发送，DTR/RTS 关），盒子仅蓝色 USB 3.0 口供电。
- 一启；采集上限 300 秒，最后一条 MMC-DIAG 后静默 120 秒即停。唯一例外：U-Boot 的 SD 识别失败回落 eMMC 进 Android 时，允许断电重上一次。
- **本轮是首次真根启动，按高风险轮次处理**：启动前先做回滚确认——拔卡上电应回落 LineageOS（只验这一项，验完断电再插卡执行正式一启）。
- 结束拔卡。

## 判读（分段，照实报告，日志交回）
1. 布局：两窗为真值——`published window "SystemOS" lba=12122112 bytes=3303014400`、`published window "OS" lba=249856 bytes=6077580800`（发布顺序 SystemOS 先、OS 后；LBA 为各自窗口在卡上的绝对位置）。
2. 窗头 FNV：SystemOS `0xdced5d17aaa5079f`、OS `0x181cdac6e5117fb4`。
3. 根选择与认证：出现 `MMC-DIAG: root authorized dev=… -> 1` 且**无** `rootvp not authenticated` panic = WP12c-3 阶段 1 定级。
4. 其后推进量照实记录（Data 卷/SystemOS 缓存未就位导致的停滞或 panic 是预期内的下一段入口，不是本启失败）。

## 归档与报告
- 归档 `probeL1b11.log`、`probeL1b11-meta.txt`、`l1b11-write-result.txt`（含写后断言结果与各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
