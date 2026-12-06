# 探针 L1b-b18 任务书：b17 确定性检验（同镜像重跑，延长采集）

> 前提：b17 已证 loader 放行、packed 见证、Data 卷挂载成功，但停在 launchd 之前（dyld 缓存流式读中途静默，见 notes/73）。本轮零变量检验：**不写卡、不换任何文件**，卡上仍是 b17 已验写入的同一镜像；唯一变化是采集时长。

## 卡确认（只读）
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`，合则视为 b17 写入未变，不重写。

## 启动与采集（与 b17 的唯一差别在时长）
- 参数同 b17：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），**上限 900 秒；最后一条日志后静默 300 秒才停**。唯一例外同前（U-Boot 回落 eMMC 时断电重上一次）。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. loader/packed/挂载三段应与 b17 逐项复现（Bad Buffer Size=0、packed=1、disk5s1 Data mount-complete、manifest 见证 2 行）。
2. **本轮核心**：bulk 汇总最终停在哪一行（reads/blocks 原文照录）；是否出现 load_init_program 之后的 root authorized 行、是否出现 `hello, launchd`。
3. 若越过 hello：继续按 b17 书第 4 项判 DATA_MOUNT 下游（fixup 只读、keybag、persona），推进量照实记录。

## 归档与报告
- 归档 `probeL1b18.log`、`probeL1b18-meta.txt`（无写卡，不产 write-result；meta 中注明本轮未写卡、卡确认结果）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
