# 探针 L1b-b13 任务书：MesonMmc v1.9 吞吐验证（kernel18）

> 前提：第二十三轮构建完成、kernel18 已归档。本轮与 b12 的唯一变量是驱动 v1.9（bulk 期静默）+ 采集窗放宽到 600 秒；卡布局、载荷参数、userdata 全不变。

## 材料（Muse 构建 b13 套件后补发哈希）
- `D:\caogao\wp9\card-b13-head.img.gz`：sha256 `8ce6750039d5706f4e2fc80c82466e200d2395620fae77a50c6336263b6df71a`；解压 `card-b13-head.img` 134,217,728 B，sha256 `cb114e2b69a0be6886cccb404326f5feb5243dc9c57b0c1c8f5bb40e8118a571`（GPT 与 b11/b12 相同，p1 内为 kernel18 载荷）。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB**（清单区）sha256 与 `userdata.img` 首 1 MiB 合（全量哈希门自 b13 起取消，见下注）。

## 写入（按 E0101 裁定）
- **只写 head.img 前 126,877,696 B（LBA 0..247807，GPT + p1）**，尾部 7 MiB 不写。
- 读回断言：主 GPT p1/p2/lastUsable 同前；备 GPT myLBA = 61081599；p1 uxboot.img sha256 `5e0b7627d646f06d1c97591f12cc792ddf02cb602b745f040076e9396e7423f3`（与套件值合）；**写后 userdata 首 1 MiB 哈希不变**（边界未越界的充分证据：写长固定 126,877,696 B，越界只能从首 MiB 开始）。

## 启动与采集
- 参数同 b12：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），**上限 600 秒**；最后一条日志后静默 120 秒即停。唯一例外同前（U-Boot 回落 eMMC 时断电重上一次）。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. 回归：两窗 FNV、发布序、BSD root disk3s1、root authorized -> 1、rootvp = 0。
2. v1.9 生效：出现 `MMC-DIAG: bulk phase begin`；其后出现 `MMC-DIAG: bulk reads=… blocks=…` 汇总行；窗口发布后**不应**再有逐命令 cmd/poll 打印。
3. 阶段 2 复现：`volume device for 8846FE78… is /dev/disk4s1`、disk4s1 mount-complete、无 mount failed panic。
4. 推进量：load_init_program 之后——ignition 横幅是否出现、libSystem 是否装载、launchd 是否越过 b12 停点；其后停点照实记录（预期可能止于 Data 卷缺失，WP12c-4 证据）。

## 归档与报告
- 归档 `probeL1b13.log`、`probeL1b13-meta.txt`、`l1b13-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。

> 注（2026-12-02 晚，老板质询后修订）：userdata 全量回读约 9.38 GB、
> 每次约 10 分钟。b11（首次写入）与 b12（E0101 边界裁定后的首次
> 只换头）做全量有具体理由；此后每轮例行全量属过度验证——卡状态
> 自上轮验后未变（驱动只读、仅拔插存放），且每次启动本身就会验
> 清单 SHA256 + 两窗头 FNV + APFS 结构，损坏会响亮失败。今后
> 只做首/尾抽验，全量仅在新介质首写、出现异常、或卡被他用后做。
