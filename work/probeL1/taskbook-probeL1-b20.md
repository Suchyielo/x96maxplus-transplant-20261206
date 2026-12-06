# 探针 L1b-b20 任务书：b19 同镜像重跑（fsck 窗口定性）

> 前提：b19 种子三段成立，但停在 fsck 任务窗口内、写路径判据未到达（notes/75）。本轮零变量：**不写卡、不换文件**，卡上仍是 b19 已验写入的同一镜像；采集参数与 b19 相同。

## 卡确认（只读）
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`，合则视为 b19 写入未变，不重写。

## 启动与采集
- 参数同 b19：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），上限 900 秒；最后一条日志后静默 300 秒即停。唯一例外同前。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. 三段复现：loader 无 refused；NRB packed=1、bytes=0x1180C0、capacity=4194304；Data mount-complete；hello, launchd。
2. **本轮核心一**：fsck 是否完成（mount-phase-1 是否出现）；bulk 汇总最终停行原文照录。
3. **本轮核心二**（若越过 fsck）：按 b19 书第 3 项判写路径——`device is not ready` 计数、keybag 有无 FATAL、persona 是否越过 ID:100；推进量照实记录。

## 归档与报告
- 归档 `probeL1b20.log`、`probeL1b20-meta.txt`（无写卡，不产 write-result；meta 注明未写卡与卡确认结果）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
