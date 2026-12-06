# 探针 L1 重跑任务书（kernel10：MesonMmc v1.3 START 对齐 + 分段诊断）

背景：L1a-k9（E0073）——CMD17 不返回、静默停住。分析
（notes/51、52 / F0060）定界卡点在 snapshot 与 CMD17 结果
打印之间，头号假设是厂商 U-Boot 2015.01 在 SD_EMMC_START
留下的描述符引擎状态。kernel10 已入核 v1.3：snapshot 增
START 原值、sendCommand 开头写 START=0、mode-1 分段打印
与轮询进度打印（MMC-DIAG 51 条）。本轮两启同判据，L1a
无论成败都将给出 START 继承值与卡点落点。套件已由 Muse
送达 `D:\caogao\wp9\` 并验远端哈希（见下表）。

## 文件表（Muse 侧脚本生成）

| 文件 | 字节 | sha256 |
|---|---|---|
| card-L1a-k10.img.gz | 10,662,668 | ec870a03a2f345d58556c0d976c9626867432a68540285595cb564fe92694817 |
| card-L1b-k10.img.gz | 10,662,667 | 8cd013927558b0b2c8f0e23c3a513fc60f6c9fdd58d7d0c18ec140b2a1f4208f |
| card-L1a-k10.img（解压后） | 134,217,728 | f534bbc8c06fbdf6ef65ac1903197a8ab973188f60d2bb635730a27a4c249d70 |
| card-L1b-k10.img（解压后） | 134,217,728 | 7c9c01bca6810bcfddd43e5bea4fd3e78e7f7a2b44ba5c57c0f7f84a0b37fce6 |

本地先验：两 payload 各过独立验证器 58/58（Muse 交付前
复跑确认）；两卡镜像各过独立验证。uxboot 均 54,908,928 B。

## 执行（两启，同一张卡先后写两次）

### 通用纪律（与前轮相同）
- 写卡目标盘按既往识别法锁定：USB Mass Storage / 29.13 GB /
  序列号 121220160204、非系统盘非 D 盘；写前报盘号与识别串。
- 整盘写入后**全量回读 sha256**，与表中 .img 哈希逐字合才
  上机（READBACK_MATCH=YES）；附带报 mbr_sig / gpt_sig。
- 串口全程采集（COM5）；若输出停止，静默满 120 s 即停采
  并按非预期终点报告（与 k9 轮同规）。
- 本轮不做回滚采集（拔卡即回滚，SD 探针惯例）。

### 第一启 L1a（meson-mmc=1，被动模式 + v1.3 诊断）
1. 解压 card-L1a-k10.img.gz（先验 .gz 哈希），写卡、回读验。
2. 装卡上电，采集至终点。预期 MMC-DIAG 序列：
   - `start mode=1`
   - `snapshot clock=… cfg=… status=… irqen=… start=0x…`
     （**start 原值逐字报**——本轮首要取证）
   - `dma ready phys=0x… bytes=262144`
   - `passive preparing` → `passive issuing CMD17 lba0`
   - `cmd17 issued arg=0x0 cfg=0x… dat=0x…`
   - 可能有 `poll spin=… status=0x…` 若干条与 `poll exit …`
   - `passive CMD17 ok=1 … sig510=55aa`（修复成立的判据）
   - 终点：`rootvp not authenticated` panic（桩根预期终点）。
3. 若中途静默停住：**最后一条 MMC-DIAG 原文**即卡点定位，
   连同已出现的全部 MMC-DIAG 行逐字报，停手，不跑 L1b。
4. 存档：`probeL1a4.log` + `probeL1a4-meta.txt` +
   `l1a4-write-result.txt`。

### 第二启 L1b（meson-mmc=3，发布模式；仅 L1a 全过才跑）
5. 断电后写 card-L1b-k10.img（同样先验哈希、回读验），装卡上电。
6. 预期在 CMD17 成功之外增加：
   - `card ready rca=0x… blocks=…`；
   - `userdata partition lba 247808..255999`；
   - 两条 `window "…" head fnv1a64=…`：SystemOS =
     `0x9e214734ed86fa25`、OS = `0xa42386302b3fcc0d`（逐字对）；
   - 两条 `published window "…"`：**SystemOS 先、OS 后**；
   - 终点同为桩根 panic。
7. 存档：`probeL1b.log` + `probeL1b-meta.txt` +
   `l1b-write-result.txt`。

## 报告
追加 `D:\caogao\wp9\probeL1-说明.txt`（前段逐字节保留）：
两启各自的写卡/回读结果、MMC-DIAG **全量原文**（本轮诊断
行是分析依据，不许只报计数）、FNV 对位结果、终点行。
任一启出现预期外现象即停手报告，不重试、不改镜像。
盒子终局停在 panic 或静默均可断电，卡留盒内即可。
