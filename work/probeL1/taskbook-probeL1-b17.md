# 探针 L1b-b17 任务书：PackedRAMDisk 修复验证（kernel21 + 真种子，套件轮）

> 前提：b16 停在 loader 拒绝（`Bad Buffer Size`，根因见 notes/72）。本轮唯一变量：ADT 的 memory-map 槽名 `RAMDisk` → `PackedRAMDisk`（新 ADT 5a5ed590…，与 b11 ADT 仅此一处不同）。kernel21、种子、卡布局、启动参数、userdata 全不变；无构建。

## 材料
- `D:\caogao\wp9\card-b17-head.img.gz`：sha256 `dac1365f432062194a582666c62d6e6404c3aa42793c0f5701089ef5ba6c95d9`；解压 `card-b17-head.img` 134,217,728 B，sha256 `d973ec031a34234b8aeed0ee8f7e9ef1ee0815874b2115fd23e48998ae3a1293`（GPT 与 b11–b16 相同，p1 内为 b17 载荷）。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`。

## 写入（按 E0101 裁定）
- **只写 head.img 前 126,877,696 B（LBA 0..247807，GPT + p1）**，尾部 7 MiB 不写。
- 读回断言：主 GPT p1/p2/lastUsable 同前；备 GPT myLBA = 61081599；p1 uxboot.img sha256 `8bb5724fdb5987cd19ff418eb610a4446497ab8be9747c52148cf82edef0e2fb`；**写后 userdata 首 1 MiB 哈希不变**。

## 启动与采集
- 参数同 b16：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），上限 600 秒；最后一条日志后静默 120 秒即停。唯一例外同前。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. **loader 放行（本轮新判据）**：无 `boot refused: Bad Buffer Size`；出现 `Darwin Kernel Version` 与内核命令行；DARWINBOOT 的 used 行中 ramdisk 应为约 1,077,376（打包本体记账）。
2. **RamBlock packed 见证**：`NRB-DIAG` 行中 packed 槽被读到（`packed=1` 一组），无 `both slots present, refusing`、无 `range rejected`。
3. 回归 + 阶段 2/carrier/清单复现：同 b16 书第 1–2 项（FNV、发布序、disk3s1、root authorized、disk4s1 mount-complete、manifest 见证 2 行、清单报错 0）。
4. **DATA_MOUNT 判据**（承 b16 书第 3 项）：无 `offline scratch Data mount failed` panic；fixup-mobile-tmp 不再 Read-only；keybag 不再 FATAL、无 REBOOTING INTO RECOVERY；persona.kb 写入不失败。
5. fstab 与 BindFS 两行照实计数（不判罪）；推进量照实记录（最终停点原文）。

## 归档与报告
- 归档 `probeL1b17.log`、`probeL1b17-meta.txt`、`l1b17-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
