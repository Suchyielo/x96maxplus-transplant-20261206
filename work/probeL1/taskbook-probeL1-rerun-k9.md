# 探针 L1 重跑任务书（kernel9：MesonMmc v1.2 write32 修复已入核）

背景：L1a-k8 已证驱动真机启动（personality 闭环），但首条
CMD17 因 sendCommand 三处 write32 实参反序而 data abort
（E0071）。第十四轮已把 v1.2 修复入核，kernel9 已验：
`= MesonMmc`=1、MMC-DIAG=45、MesonMmc=142、sha256 与 kernel8
不同。本轮两启与 L1 原设计同判据，唯一变量是这三行修复。
套件已由 Muse 送达 `D:\caogao\wp9\` 并验远端哈希（见下表）。

## 文件表（Muse 侧脚本生成）

| 文件 | 字节 | sha256 |
|---|---|---|
| card-L1a-k9.img.gz | 10,665,243 | 5ce1adc349d5c0160e8e2912aedd4a70cb8cf6ba42a10977a98beff0f38affdf |
| card-L1b-k9.img.gz | 10,664,932 | caa75abfd214d7e23556802697f35287651c5b865637c9f94d0cb9c556888a9f |
| card-L1a-k9.img（解压后） | 134,217,728 | 5c6aae3dfe8990bfdbae3452654df610c850b987fc64589a904f14bc65f12be1 |
| card-L1b-k9.img（解压后） | 134,217,728 | 3f78a92309aa2a757c91d0f36aa71ffdbb9d8c6f283af131c112501265b315f4 |

本地先验：两 payload 各过独立验证器 58/58（Muse 交付前
复跑确认）；两卡镜像各过独立验证（GPT CRC、FAT 回读逐字节、
SHNGROOT 重解析）。uxboot 均 54,908,928 B（已证尺寸级）。

## 执行（两启，同一张卡先后写两次）

### 通用纪律（与 L1a 相同）
- 写卡目标盘按 L1a 的识别法锁定：USB Mass Storage / 29.13 GB /
  序列号 121220160204、非系统盘非 D 盘；写前报盘号与识别串。
- 整盘写入 134,217,728 B 后**全量回读 sha256**，与表中 .img
  哈希逐字合才上机（READBACK_MATCH=YES）；签名附带报
  mbr_sig / gpt_sig。
- 串口全程采集（COM5）；每启日志单独存档，命名见下。
- 本轮不做回滚采集（拔卡即回滚，SD 探针惯例）。

### 第一启 L1a（meson-mmc=1，被动模式）
1. 解压 card-L1a-k9.img.gz（先验 .gz 哈希），写卡、回读验。
2. 装卡上电，采集至终点。预期：
   - 启动链：U-Boot `init_part() PART_TYPE_EFI`、四文件读成功；
   - MMC-DIAG：`start mode=1`、`snapshot clock=… cfg=… status=…
     irqen=…`（k8 已见此两行）、**`passive CMD17 ok=1 …
     sig510=55aa`**（本轮新增预期：三处 write32 修复后 CMD17
     应能完成；ok 与签名是 A1/A2 继承状态假设的判据，如实报
     实际值）；
   - 终点：`rootvp not authenticated` panic（桩根预期终点）。
3. 存档：`probeL1a3.log` + `probeL1a3-meta.txt` +
   `l1a3-write-result.txt`（写卡与回读全过程）。

### 第二启 L1b（meson-mmc=3，发布模式）
4. 断电后写 card-L1b-k9.img（同样先验哈希、回读验），装卡上电。
5. 预期在 L1a 各项之外增加：
   - `card ready rca=0x… blocks=…`；
   - `userdata partition lba 247808..255999`；
   - 两条 `window "…" head fnv1a64=…`：SystemOS =
     `0x9e214734ed86fa25`、OS = `0xa42386302b3fcc0d`（逐字对）；
   - 两条 `published window "…"`：**SystemOS 先、OS 后**；
   - 终点同为桩根 panic。
6. 存档：`probeL1b.log` + `probeL1b-meta.txt` +
   `l1b-write-result.txt`。

## 报告
追加 `D:\caogao\wp9\probeL1-说明.txt`（前段逐字节保留）：
两启各自的写卡/回读结果、MMC-DIAG 全量计数与关键行原文、
FNV 对位结果、终点行。任一启出现预期外现象（驱动报错、
CMD17 失败、FNV 不合、非预期 panic 点）即停手报告，不重试、
不改镜像。盒子终局停在 panic 可断电，卡留盒内即可。
