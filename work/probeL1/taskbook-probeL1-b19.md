# 探针 L1b-b19 任务书：2 GiB 种子写路径验证（kernel21 不变，套件轮）

> 前提：种子已由 8 GiB 缩至 2 GiB（macOS 会话，E0115；卷 UUID 不变、内容抽查在）。本轮唯一变量：载荷 data.img 换缩容种子（`data-seed-21H461-2g.dbr`，8b88ad37…）。kernel21、packed ADT、卡布局、启动参数、userdata 全不变；无构建。

## 材料
- `D:\caogao\wp9\card-b19-head.img.gz`：sha256 `e0b1dbb5596ad15d90186b199205deea055a052d6135cf5a0ad3177f90514ec3`；解压 `card-b19-head.img` 134,217,728 B，sha256 `2229585e99ff8c380ec5fc98d0d3dba6afdcf79493d96739f7f2ad1ce11f3039`（GPT 与 b11–b18 相同，p1 内为 b19 载荷）。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`。

## 写入（按 E0101 裁定）
- **只写 head.img 前 126,877,696 B（LBA 0..247807，GPT + p1）**，尾部 7 MiB 不写。
- 读回断言：主 GPT p1/p2/lastUsable 同前；备 GPT myLBA = 61081599；p1 uxboot.img sha256 `7b36e48ba15343fad0549f7a6371fe8dea0f4ffed102c355f1880ffee0f43d08`；**写后 userdata 首 1 MiB 哈希不变**。

## 启动与采集
- 参数同 b18：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），上限 900 秒；最后一条日志后静默 300 秒即停。唯一例外同前。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. loader/packed 复现：无 `boot refused`；NRB-DIAG `packed=1`、bytes=0x1180C0（=1,147,072，缩容种子本体）【更正 2026-12-03：原书误作 0x118060（=1,146,976），系笔误；b19 执行方照实测值 0x1180C0 记录并指出，E0116】；registering capacity 应为 **4194304 blocks**（2 GiB 盘）；无双槽拒绝/range rejected。
2. 回归 + 挂载复现：FNV 双合、manifest 见证 2 行、root authorized、disk5s1 Data mount-complete（UUID 64C39613-…）、hello, launchd、mount-phase-1/2、fixup already-exists。
3. **写路径判据（本轮核心）**：`device is not ready` = 0；keybag 任务无 `FATAL KEYBAG ERROR`、无 `REBOOTING INTO RECOVERY MODE`（systembag.kb 应建成）；persona 阶段 UMD_INIT 越过 `Allocating kernel persona for System/Default PersonaID:100` 并完成 System/Personal persona 创建。
4. fstab/BindFS/data-volume-missing 照实计数（不判罪）。
5. 推进量照实记录（越过 persona 之后跑到哪些任务/服务、最终停点原文）。

## 归档与报告
- 归档 `probeL1b19.log`、`probeL1b19-meta.txt`、`l1b19-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
