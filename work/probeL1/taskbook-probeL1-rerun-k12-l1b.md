# 探针 L1b 重跑任务书（kernel12：MesonMmc v1.5.2 取证版）

背景：L1b 已卡两轮（E0076/E0078/F0062）——热路径 CMD17
轮询 spin=0 报完成但数据无 GPT 签名（疑完成沿不可靠、
memcpy 与 DMA 赛跑，未证）；冷初始化停在 init: begin
之后（疑 CLOCK 写，未证）。kernel12 的 v1.5.2 是取证版：
每条命令有 pre / issued / poll exit / settled 四点状态
（settled 带 5 ms 沉降窗），GPT 签名失败转储 scratch 头
字节，initCard 逐步打印且冷路全程不写 CLOCK。本轮**只跑
L1b 一启**，目标是把两个问题一次定论。套件已由 Muse
送达 `D:\caogao\wp9\` 并验远端哈希（见下表）。

## 文件表（Muse 侧脚本生成）

| 文件 | 字节 | sha256 |
|---|---|---|
| card-L1b-k12.img.gz | 10,662,839 | 23b8036b63072212dd45e8a94badb85d692eb8822de998b66cad2206f5ff914f |
| card-L1b-k12.img（解压后） | 134,217,728 | 905d9b1d3574b5d534a68fbd4453f049f8305c2c022c421ac93314d5df35a274 |

（同批还有 card-L1a-k12，本轮不用。）本地先验：payload
过独立验证器 58/58；卡镜像因本机工具链缺失改用等价验证
（p1 外字节与 k11 模板逐字同、userdata 分区与微镜像逐
字节同、四文件经 pyfatfs 抽出逐一比对源文件），Muse 已
在交付说明中注明。

## 执行（仅一启：L1b，meson-mmc=3）

纪律与前轮相同：
- 写卡目标盘按既往识别法锁定：USB Mass Storage / 29.13 GB /
  序列号 121220160204、非系统盘非 D 盘；写前报盘号与识别串。
- 解压前先验 .gz 哈希；整盘写入后**全量回读 sha256** 与
  表中 .img 哈希逐字合才上机（READBACK_MATCH=YES）；
  附带报 mbr_sig / gpt_sig。
- 串口全程采集（COM5）；若输出停止，静默满 120 s 即停采
  并按非预期终点报告。本轮不做回滚采集。

预期与判读（MMC-DIAG 会有很多行，属正常）：
- 热路径首读（LBA1）四点状态：`cmd pre status=…`（清后
  状态，EOC 应为 0）、`cmd17 issued arg=0x1 …`、
  `poll exit spin=… status=…`、`poll settled status=…`。
- 若沉降窗后数据转正：出现 `warm layout ok blocks=…
  (inherited state)`，随后 `userdata partition lba
  247808..255999 bytes=4194304`、两条 FNV（SystemOS =
  `0x9e214734ed86fa25`、OS = `0xa42386302b3fcc0d`，逐字对）、
  两条 `published window`（SystemOS 先、OS 后），终点为
  桩根 `rootvp not authenticated` panic —— 全程通过。
- 若仍无 GPT 签名：`layout head=… tail510=…` 转储行逐字
  报（数据到底是什么，全靠这一行）；随后自动回退冷路，
  init 逐步行（`init: irq off` / `init: status cleared
  st=…` / `init: cfg written …` / `init: clock kept …`）
  与各 CMD 的四点状态会给出落点；若再次静默，**最后一
  条 MMC-DIAG 原文**即定位，停手报告。

存档：`probeL1b3.log` + `probeL1b3-meta.txt` +
`l1b3-write-result.txt`。

## 报告
追加 `D:\caogao\wp9\probeL1-说明.txt`（前段逐字节保留）：
写卡/回读结果、MMC-DIAG **全量原文**（四点状态与转储行
是本轮的定论依据，不许只报计数）、FNV 对位结果、终点行。
出现预期外现象即停手报告，不重试、不改镜像。盒子终局
停在 panic 或静默均可断电，卡留盒内。
