# 探针 L1b-b14 任务书：CACHE_CARRIER 验证（kernel19）

> 前提：第二十四轮构建完成、kernel19 已归档。本轮与 b13 的唯一变量是 CACHE_CARRIER 旗标；卡布局、载荷参数、userdata 全不变。

## 材料（Muse 构建 b14 套件后补发哈希）
- `D:\caogao\wp9\card-b14-head.img.gz`：sha256 `92c8697bce6bbfed3dd5c7afd2459fee9f22686a13a3ac749b80973d12553f3c`；解压 `card-b14-head.img` 134,217,728 B，sha256 `07774a0bde69a0e9278c0d83d27b6feeadbbd434fec74fa087fd083b3ded9494`（GPT 与 b11–b13 相同，p1 内为 kernel19 载荷）。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB**（清单区）sha256 与 `userdata.img` 首 1 MiB 合（续140 抽验规矩）。

## 写入（按 E0101 裁定）
- **只写 head.img 前 126,877,696 B（LBA 0..247807，GPT + p1）**，尾部 7 MiB 不写。
- 读回断言：主 GPT p1/p2/lastUsable 同前；备 GPT myLBA = 61081599；p1 uxboot.img sha256 `4b54701f5f47cb816587164950e749ec263fc445f5e33084d8850c839121a154`；**写后 userdata 首 1 MiB 哈希不变**。

## 启动与采集
- 参数同 b13：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），上限 600 秒；最后一条日志后静默 120 秒即停。唯一例外同前（U-Boot 回落 eMMC 时断电重上一次）。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. 回归：两窗 FNV、发布序、BSD root disk3s1、root authorized -> 1、rootvp = 0；bulk phase begin 与 bulk 汇总行在位。
2. 阶段 2 复现：`volume device for 8846FE78… is /dev/disk4s1`、disk4s1 mount-complete、无 mount failed panic。
3. **carrier 判据**：`not on process' root volume nor preboot volume` **不再出现**；`dyld cache '(null)' not loaded` 不再出现；libSystem 装载（无 `Library not loaded: /usr/lib/libSystem.B.dylib`）。
4. 推进量：launchd 越过 b13 停点后照实记录——ignition 横幅是否出现、其后停点（预期可能止于 Data 卷缺失或 shared_region 的其他检查，以日志为准，不预设）。

## 归档与报告
- 归档 `probeL1b14.log`、`probeL1b14-meta.txt`、`l1b14-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
