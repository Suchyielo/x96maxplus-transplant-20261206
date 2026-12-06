# 探针 L1 任务书：MesonMmc 驱动首次上机（两启）

> 目的：kernel7（含 MesonMmc 驱动）首次上机。L1a 被动探针
> （meson-mmc=1：只读寄存器快照 + 继承状态下发一条 CMD17，
> 验证假设 A1/A2——U-Boot 用过这张卡后时钟/引脚/电源状态
> 留存进 XNU）；L1b 全程（meson-mmc=3：卡初始化 → GPT 扫描
> → SHNGROOT 校验 → 发布微型窗口），窗口头 FNV 与离线值
> 对照。本轮卡是 GPT 分区（首次），启动链能否从 GPT 卡的
> FAT 分区照常起 cfgload 本身也是待验项。
> 卡的原有内容（K5 套件）已由 Muse 全部归档，整盘覆盖
> 安全；拔卡回 LineageOS 的回滚路径不变，本轮不做回滚采集。

## 1. 材料（D:\caogao\wp9\，Muse 已 SCP，哈希已在远端验过）

| 文件 | 字节 | sha256 |
|---|---|---|
| card-L1a.img.gz | 10665339 | `0cfa6adfd0fad0e57c5c02c615040d9886f92f62327be1b6335169b25ce2cea5` |
| card-L1b.img.gz | 10665337 | `fce86107d6c35deb62b2374475f1cab74f22563882f4ee5e98f27279871b4d56` |

解压后整盘镜像（各 134,217,728 B）：
- card-L1a.img sha256 `25fdc3ebdd2cc57fdb93f958ece858d70378e01b884ce1a19a6f99da7e02ab90`
- card-L1b.img sha256 `f68801eabeb9d86460f486ea5a802e8b1b9ad0746b2519345090089bd5331c18`

镜像结构（两张仅 uxboot.img 不同）：GPT；p1「BOOT」FAT32
（cfgload/uxcfg2/uxdtb.img/uxboot.img，与历轮同一组启动
文件，uxboot 仍为 54,908,928 B 已证尺寸级）；p2「userdata」
4 MiB 微型 SHNGROOT 镜像（SystemOS 窗口 @1 MiB、OS 窗口
@2 MiB，内容为确定性图案）。

## 2. 写卡（两启各一次，流程相同）

1. 先确认目标设备是 TF 卡（报型号/容量核对，不是系统盘
   或 D 盘），再把镜像**整盘原始写入**（不是拷文件）。
2. 写后回读卡的前 134,217,728 B 算 sha256，必须与对应
   镜像一致；不一致重写一次，仍不一致停手报告（读卡器
   嫌疑——换读卡器/接口再报）。
3. 串口（CH340 COM5，沿用既定参数）全程采集，日志分别存
   `D:\caogao\wp9\probeL1a.log` / `probeL1b.log`；上电后
   采集到出现桩根 panic 终点或 120 秒无新输出为止。

## 3. 预期与判读（逐字报回 MMC-DIAG 行，不做删改）

两启共同：先出现 `MMC-DIAG: start mode=N` 与
`MMC-DIAG: snapshot clock=0x… cfg=0x… status=0x… irqen=0x…`；
其后内核应照常走到 K5 已证终点（桩盘挂载后
`rootvp not authenticated` panic）——到不了也要如实报
停在哪里。

- **L1a**：`MMC-DIAG: passive CMD17 ok=1 … sig510=55aa`
  为 A1/A2 成立的证据（LBA0 是保护 MBR，签名 55aa；
  first16 多半为 0）。ok=0 或 snapshot 全 0 则假设不成立，
  照实报数值。
- **L1b**：依次期望
  `card ready rca=0x… blocks=…`、
  `userdata partition lba 247808..255999 (4 MiB)`、
  `window "SystemOS" head fnv1a64=0x9e214734ed86fa25`、
  `window "OS" head fnv1a64=0xa42386302b3fcc0d`、
  两条 `published window …`（SystemOS 先、OS 后）。
  FNV 对不上或中途出现 layout/card init 失败行，照实报。

## 4. 报告

- 两次写卡的回读 sha256 与目标设备确认信息；
- 两份串口日志全文存档（路径如上），并在给老板的汇报里
  逐字摘录全部 MMC-DIAG 行 + 每启的终点行（panic 原文或
  超时说明）；
- GPT 卡若启动链起不来（无 cfgload 输出），停手报现象，
  不改镜像、不换回 FAT 卡试（先等 Muse 判读）。
