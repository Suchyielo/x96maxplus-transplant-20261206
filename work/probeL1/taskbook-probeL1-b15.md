# 探针 L1b-b15 任务书：BOOT_MANIFEST 验证（kernel20）

> 前提：第二十五轮构建完成、kernel20 已归档。本轮与 b14 的变量是 BOOT_MANIFEST 旗标 + MesonMmc v1.10 第三钩；卡布局、载荷参数、userdata 全不变。

## 材料（Muse 构建 b15 套件后补发哈希）
- `D:\caogao\wp9\card-b15-head.img.gz`：sha256 `921595f2a38b6a07baded46d630a4e8a5fad22158d05bd6c007893c864e29106`；解压 `card-b15-head.img` 134,217,728 B，sha256 `41e5373dd210ce7673b1abd903c3dcf41e0d27dded29171f6199f3728d35d79e`（GPT 与 b11–b14 相同，p1 内为 kernel20 载荷）。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`（userdata.img 首 1 MiB 定数，续140）。

## 写入（按 E0101 裁定）
- **只写 head.img 前 126,877,696 B（LBA 0..247807，GPT + p1）**，尾部 7 MiB 不写。
- 读回断言：主 GPT p1/p2/lastUsable 同前；备 GPT myLBA = 61081599；p1 uxboot.img sha256 `9280f59dd3b588e472ed40a8f7cd6c5454a0c33dda679756c64a5896ae95d7f1`；**写后 userdata 首 1 MiB 哈希不变**。

## 启动与采集
- 参数同 b14：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），上限 600 秒；最后一条日志后静默 120 秒即停。唯一例外同前（U-Boot 回落 eMMC 时断电重上一次）。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. 回归：两窗 FNV、发布序、BSD root disk3s1、root authorized -> 1、rootvp = 0；bulk 汇总行在位。
2. 阶段 2 + carrier 复现：disk4s1 mount-complete；`not on process' root volume nor preboot volume` = 0；libSystem 装载。
3. v1.10 钩子：出现 `MMC-DIAG: manifest sha384 dev=… -> 1`（root 与 cache 各一次，共 2 行 -> 1）。
4. **清单判据**：无 `offline owner SystemOS mount failed` panic（清单失败会在挂载点 panic）；mount-phase-1 不再报 `failed to get boot manifest hash`、mount 不再 exit 66。
5. 推进量照实记录（预期下一格可能是 /filesystems/fstab 条目或 Data 需求，以日志为准）。

## 归档与报告
- 归档 `probeL1b15.log`、`probeL1b15-meta.txt`、`l1b15-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
