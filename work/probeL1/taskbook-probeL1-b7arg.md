# 探针 L1b-b7arg 任务书：延时机制判别实验（kernel12 + latency boot-arg）

目的（一句话）：跨语料分析（notes/57）已把 IODelay 挂死
的机制定到五环代码证据——可阻塞上下文里 IODelay 阻塞在
定时器唤醒上，除非 CPU 登记 idle exit latency；登记点是
boot-arg `armcpu-idle-latency-us`（默认 0，本项目从未
喂过）。本轮给 kernel12（v1.5.2，含会挂的 settle 延时）
的 payload 加上 `armcpu-idle-latency-us=10000` 强制自旋
路径，一启判别：settled 打印出现 = 机制端到端证实。

与 b6 的唯一差异就是这条 boot-arg（已由 Muse 从成品
payload 里逐字读回确认：
`args = "-v serial=3 debug=0x14e meson-mmc=3 armcpu-idle-latency-us=10000"`）。
内核仍是 kernel12（`9ffaf728…204f`），卡已送达并验远端
哈希：

| 文件 | 字节 | sha256 |
|---|---|---|
| card-L1b-k12arg.img.gz | 10,667,119 | afe60e938e81fd9f4f2720e18e304519729eaae2e9bf6c8f4973e511f9165d14 |
| 解压后 .img | 134,217,728 | 5fd39bbe4bfa17bf4b944a959933317608f011921c5f866d0ce07625c3b51c27 |

## 执行（仅一启：meson-mmc=3）
写卡纪律同 b6（序列号 121220160204 锁定；验 .gz 哈希；
全量回读逐字合 READBACK_MATCH=YES；报 mbr_sig/gpt_sig；
U-Boot 回退 eMMC 时允许断电重启一次）。身份自检门同
b6：MMC-DIAG 必须含 `cmd pre status=` 行，否则停手。

判读：
- **settled 出现** → 机制证实。继续看流程能走多远：
  cmd18 四点状态、warm layout ok 与否、（若回退冷路）
  initCard 是否越过 CMD0 后的延时点一路走下去、FNV、
  published window、桩根 panic 终点——全部逐字记录，
  走到哪算哪（v1.5.2 没有 CMD12/重试，布局失败也属有
  效数据）。
- **settled 仍缺席**（又停在 poll exit）→ 机制假设受
  损：把日志中所有含 `ArmCpu`、`latency`、`idle` 的行
  逐字摘出附在报告里，停手。
- 静默 120 s 停采；最后一条 MMC-DIAG 原文即落点。

存档：`probeL1b7.log` + `probeL1b7-meta.txt` +
`l1b7-write-result.txt`。收尾**拔卡**（盒子恢复原系统）。

## 报告
追加 `D:\caogao\wp9\probeL1-说明.txt`（前段逐字节保
留）：写卡/回读、启动段落点、自检门、settled 有无、
MMC-DIAG **全量原文**、流程终点行。不改源码/镜像。
