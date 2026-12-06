# 探针 L1b 重跑任务书（更正卡 k12r：真正的 MesonMmc v1.5.2 首跑）

先更正上一轮：card-L1b-k12 里的内核经 Muse 复核是
kernel11（v1.4），不是 kernel12——Muse 制卡流水线中途
中断、L1b 产物未更新而验证未识破，b3/b4/b5 三启跑的都是
v1.4。三启证据本身有效（已登记 E0082/F0063），但 v1.5.2
至今未上机。本轮用**更正卡**重跑，文件名带 r 以防混淆。
文件已由 Muse 送达 `D:\caogao\wp9\` 并验远端哈希：

| 文件 | 字节 | sha256 |
|---|---|---|
| card-L1b-k12r.img.gz | 10,665,443 | 21207c3a2c1d8f26aa64774b256ba0167022452a68a7eaa7f5c076b204573f4d |
| 解压后 .img | 134,217,728 | 6acf45aabd656af78fced75caebad3dea5b7bfae2e0b7e07bbee29aad65e8a33 |

本轮新制保证（Muse 侧）：l1b payload 本轮重新生成，
验证器内嵌 kernel pin 先断言 = kernel12 的
`9ffaf728…204f` 后才跑验证，58/58；卡内 UXBOOT.IMG 与
该 payload 的 uxboot 逐字节一致（内容验证）。

## 执行（仅一启：L1b，meson-mmc=3）

写卡纪律同前（目标盘序列号 121220160204 锁定；解压前验
.gz 哈希；全量回读 sha256 与 .img 哈希逐字合，
READBACK_MATCH=YES；报 mbr_sig / gpt_sig）。

新增两条（源于三启证据）：
1. **U-Boot 阶段回退的处理**：若 U-Boot 400 kHz 识别
   超时且 refix 也未救回、回退 eMMC 启动 Android（日志
   出现 LOS EMMC STAGE、无 UniXNU 字样），允许**断电重
   启一次**再试；两次都回退则停手报告。每次尝试的日志
   分开存档、分别计数。若 refix 成功进入 XNU，则正常
   继续，不算重试。
2. **内核身份自检门**：进入 XNU 后，MMC-DIAG 里必须出
   现 `cmd pre status=` 行（这是 v1.5.2 独有打印）。若
   MMC-DIAG 出现但无此行，说明卡内又不是 v1.5.2 ——
   立即停手报告，不再继续判读。

预期与判读同 k12 任务书：热路径 CMD17(LBA1)/CMD18(LBA2)
的四点状态（pre / issued / poll exit / settled）；settled
后数据转正则一路 `warm layout ok` → userdata 分区 → 两
FNV（SystemOS `0x9e214734ed86fa25`、OS
`0xa42386302b3fcc0d`）→ 两条 published window → 桩根
panic 终点。若签名/CRC 仍不符，`layout head=… tail510=…`
转储行（签名失败时）与各命令 settled 状态逐字报；冷路
逐步行给出落点，静默 120 s 停采，最后一条 MMC-DIAG
原文即定位。

存档：`probeL1b6.log` + `probeL1b6-meta.txt` +
`l1b6-write-result.txt`（如有回退重试，第一份日志存
`probeL1b6a.log`）。

## 报告
追加 `D:\caogao\wp9\probeL1-说明.txt`（前段逐字节保留）：
写卡/回读、每启的启动段落点（U-Boot 识别是否超时、
refix 是否触发、gadjust 值）、自检门结果、MMC-DIAG
**全量原文**、FNV 对位、终点行。不改源码/镜像；除上
述 U-Boot 回退情形外不重试。盒子终局可断电，卡留盒内。
