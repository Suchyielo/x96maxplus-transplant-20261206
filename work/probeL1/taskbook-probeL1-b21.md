# 探针 L1b-b21 任务书：keybag 旁路验证（boot-arg 单变量，套件轮）

> 前提：b20 写路径全通、persona 完成，唯一失败项 keybag。上游探针（scripts/probe-keybag-bypass.py）给出正解：boot-arg `-apfs_shared_datavolume` 使 MKB 走无系统 keybag 允许名单路径。本轮唯一变量：载荷 args 追加该参数。kernel21、packed ADT、2 GiB 种子、卡布局、userdata 全不变；无构建。

## 材料
- `D:\caogao\wp9\card-b21-head.img.gz`：sha256 `f4085641487b25523772e51cbfade1e417a8e5bf6cc027118733fb697d01904c`；解压 `card-b21-head.img` 134,217,728 B，sha256 `901145c6412cb493cfdb95e12294494d72edc92a4ad06330c85e3ecc8c9e3303`（GPT 与 b11–b20 相同，p1 内为 b21 载荷）。
- 本轮启动参数（以日志中 DARWINBOOT command line 行为准）：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1 -apfs_shared_datavolume`。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`。

## 写入（按 E0101 裁定）
- **只写 head.img 前 126,877,696 B（LBA 0..247807，GPT + p1）**，尾部 7 MiB 不写。
- 读回断言：主 GPT p1/p2/lastUsable 同前；备 GPT myLBA = 61081599；p1 uxboot.img sha256 `f5fd51f88943a973b214bfcf235840a5e6192db6fbb24a33397e1cf21935f769`；**写后 userdata 首 1 MiB 哈希不变**。

## 启动与采集
- 串口 COM5 被动采集（零发送），上限 900 秒；最后一条日志后静默 300 秒即停。唯一例外同前。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. 三段复现：loader 无 refused；NRB packed=1、bytes=0x1180C0、capacity=4194304；Data mount-complete；hello, launchd；DARWINBOOT command line 含 `-apfs_shared_datavolume`。
2. **keybag 判据（本轮核心）**：MKB 段出现 `bootarg = 1`、`MKB_INIT: No system keybag loaded.`、`****** DONE MKB_INIT ****`；`FATAL KEYBAG ERROR` = 0、`REBOOTING INTO RECOVERY MODE` = 0。（`Could not save value` 若仍出现，照实计数、不判罪。）
3. 全序复现：fsck/mount-phase-1/2/fixup 通过；`device is not ready` = 0；persona 全过（DONE UMD_INIT）；boot task 跑到 tzinit 与 `Cache sent to launchd successfully`。
4. 推进量照实记录（Cache sent 之后还跑出什么、最终停点原文）。

## 归档与报告
- 归档 `probeL1b21.log`、`probeL1b21-meta.txt`、`l1b21-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
