# 探针 L1b 重跑任务书（kernel11：MesonMmc v1.4 热路径）

背景：L1a 已在 k10 全过（mode 1 真机验证，E0076/F0061），
本轮**只跑 L1b 一启**。v1.4 把 mode 3 改成热路径优先：
卡已被引导器识别并停在传输态，布局解析只用 CMD17/18，
先在继承状态直接解析，失败才回退冷初始化；verbose 现
覆盖全部 mode，initCard 也有阶段打印——无论走哪条路，
本轮日志都能定论。套件已由 Muse 送达 `D:\caogao\wp9\`
并验远端哈希（见下表）。

## 文件表（Muse 侧脚本生成）

| 文件 | 字节 | sha256 |
|---|---|---|
| card-L1b-k11.img.gz | 10,662,561 | c68d992c23d9f9e5068d317754d4caa6429f3fb953e7a69e594347238cdf5a7d |
| card-L1b-k11.img（解压后） | 134,217,728 | b0556b459cd5621af6392de2978ff3eee7ef499e1fd14e8097d4260661a309d0 |

（同批还有 card-L1a-k11，本轮不用。）本地先验：payload
过独立验证器 58/58、卡镜像过独立验证（Muse 交付前复跑
确认）；uxboot 54,908,928 B。

## 执行（仅一启：L1b，meson-mmc=3）

纪律与前轮相同：
- 写卡目标盘按既往识别法锁定：USB Mass Storage / 29.13 GB /
  序列号 121220160204、非系统盘非 D 盘；写前报盘号与识别串。
- 解压前先验 .gz 哈希；整盘写入后**全量回读 sha256** 与
  表中 .img 哈希逐字合才上机（READBACK_MATCH=YES）；
  附带报 mbr_sig / gpt_sig。
- 串口全程采集（COM5）；若输出停止，静默满 120 s 即停采
  并按非预期终点报告。本轮不做回滚采集。

预期 MMC-DIAG 关键行（verbose 后逐命令 issued/poll 行
会很多，属正常）：
- `start mode=3`
- `snapshot clock=… cfg=… status=… irqen=… start=0x…`
- `dma ready phys=0x… bytes=262144`
- **`warm layout ok blocks=… (inherited state)`**（热路径成立）
- `userdata partition lba 247808..255999 bytes=4194304`
- 两条 `window "…" head fnv1a64=…`：SystemOS =
  `0x9e214734ed86fa25`、OS = `0xa42386302b3fcc0d`（逐字对）
- 两条 `published window "…"`：**SystemOS 先、OS 后**
- 终点：`rootvp not authenticated` panic（桩根预期终点）

若出现 `warm layout unusable, cold init`：热路径未通，
驱动自动回退冷初始化——继续采集，init 阶段打印
（`init: begin …` / `init: clock 400k reg=…` / 各 CMD 的
issued/poll 行）会给出落点；若再次静默停住，**最后一条
MMC-DIAG 原文**即定位，停手报告。

存档：`probeL1b2.log` + `probeL1b2-meta.txt` +
`l1b2-write-result.txt`。

## 报告
追加 `D:\caogao\wp9\probeL1-说明.txt`（前段逐字节保留）：
写卡/回读结果、MMC-DIAG **全量原文**（逐命令诊断行是
分析依据，不许只报计数；行数太多时可整段贴出）、FNV
对位结果、终点行。出现预期外现象即停手报告，不重试、
不改镜像。盒子终局停在 panic 或静默均可断电，卡留盒内。
