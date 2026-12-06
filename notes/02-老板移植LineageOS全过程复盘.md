# 老板移植 LineageOS 全过程复盘（fxjl 文档）

- 日期：2026-11-28
- 来源：老板电脑 `D:\opoocode\X96max+\fxjl\` 的 14 篇过程文档，经只读 SSH 普查 + SCP/`type` 拷回 `~/workspace/tvbox/work/fxjl-docs/`，大小与远端清单逐一相同；登记为证据 **E0014**，启动链结论 **F0012**。
- 已读（逐字读完）：HANDOFF.md（29,547 B）、SUCCESS.md（13,417 B）、SUCCESS-EMMC.md（17,612 B）、STATUS.md（8,372 B）、ROOTCAUSE.md（7,092 B）、64BIT-ANALYSIS.md（13,567 B）、UART-SOP.md（10,021 B）、P0-操作手册.md（5,773 B）；**2026-11-29 补读完**：ANALYSIS.md（28,577 B）、DECODE-MATRIX.md（20,137 B）、OPTIMIZE.md（14,921 B）、WIFI-BT-FIXED.md（16,292 B）、WIFI-HOTSPOT-NOTES.md（4,397 B）全文——14 篇至此全部逐字读完，登记为证据 **E0015**。
- SERIAL-PLAN.md（11,847 B）已逐字读完（串口清单 `tvbox/notes/串口采集清单-20261129.md` 2026-11-29 补充）。下文凡引用这几篇处均标明出处与读取程度。
- 拷贝件 md5：64BIT-ANALYSIS `e2c11e1b…`、ANALYSIS `15216178…`、DECODE-MATRIX `f08d798a…`、HANDOFF `c13530fc…`、OPTIMIZE `4c03ed83…`、P0-操作手册 `05169a3c…`、ROOTCAUSE `d1ea0153…`、SERIAL-PLAN `e1b55eda…`、STATUS `47087197…`、SUCCESS-EMMC `7a3c4d6d…`、SUCCESS `74d003b0…`、UART-SOP `ddd5da37…`、WIFI-BT-FIXED `716dd2e5…`、WIFI-HOTSPOT-NOTES `e0f48bfe…`。

## 1. 全过程时间线（2026-11-22 → 11-28）

| 时间 | 阶段 | 关键文档 |
|---|---|---|
| 11-22 | 静态分析：解原厂双系统备份与 C4 的 LOS 包，设计非常规分区映射（system/product/system_ext 塞进老式分区） | ANALYSIS.md（2026-11-29 补读完） |
| 11-23 | 第一次刷机（在 CoreELEC 里跑 flash.sh 写 7 个镜像 + 清 data 前 64 MiB——误伤 CE 的 /storage，因 CE_STORAGE ≡ data 同址） | HANDOFF §4 |
| 11-23 | 首启失败：停在 SlimBox logo，内核从未执行；当时判断根因是“uImage/32 位 vs 裸 gzip/AArch64 双重不兼容” | HANDOFF §5、ROOTCAUSE |
| 11-23 | 串口接上后真相大白：经 SD 卡 cfgload 链 + 把修复 DTB 预载到 0x1000000，bootm 成功解压 AArch64 内核、五分区全挂载、进桌面。真根因 = DTB 的 /partitions 沿用 C4 表（无 offset、按 size+8MiB 间隙堆叠）+ bootm 固定从 0x1000000 取 DTB | SUCCESS |
| 11-24 | P0 拔卡启动：先试把 boot-fix4 写进 eMMC boot 分区（联锁写入成功）仍失败 → 单变量对照证明 storeboot 的 imgread 路径不工作；改在 CE_FLASH 放 cfgload 四件套，拔卡从 eMMC 进桌面 | P0-操作手册、SUCCESS-EMMC |
| 11-24 | 交付状态整理：Aerial 桌面、显示模式实测、Wi-Fi/BT 四层缺口定位 | STATUS、OPTIMIZE（2026-11-29 补读完） |
| 11-25~27 | Wi-Fi/蓝牙修复（自编 8822cs.ko + libbt-vendor 等）、解码矩阵与 4K 修复（内核 2 字节 patch，ion 堆 96→192 MiB）、热点问题记录、64 位分析 | WIFI-BT-FIXED、DECODE-MATRIX、WIFI-HOTSPOT-NOTES（2026-11-29 补读完）、64BIT-ANALYSIS |
| 11-28 | 全量备份归档 LOS24BF（见 tvbox E0006） | LOS24BF README/00-清单 |

## 2. 对 Apple TV 项目最有价值的五条事实

1. **bootm 能启动 AArch64**（推翻 HANDOFF/ROOTCAUSE 的早期判断）：本机 U-Boot 2015.01 经 cfgload 链亲手启动过两个 AArch64 Android 镜像——CoreELEC kernel.img（头 v0、lzop、ramdisk 6.26 MB，SERIAL-PLAN 前 60 行）与 LOS losboot（头 v1、gzip）。UniXNU 第 1 层正是这类镜像（F0012）。
2. **storeboot 路径是死的**：`imgread kernel boot` 在本机不工作（单变量对照实验，SUCCESS-EMMC §1）；一切实验走 cfgload（SD 或 CE_FLASH），这也是 UniXNU 载荷的送入通道。
3. **DTB 必须由我们在 bootm 前放到 0x1000000**，且 DTB 的 /partitions 表决定内核眼中的分区世界——做 XNU 的设备树时同理：内存/保留区描述错一位，全链皆错。
4. **内核是 64 位的、用户态才是 32 位**（64BIT-ANALYSIS）：静态 aarch64 程序今天就能在盒子上跑（EXIT=42）；32 位是 Android BSP 的包袱，与 SoC/内核能力无关——对 XNU（纯 arm64）是利好基线。
5. **工具与脚本资产可复用**：`tools/`（AmlogicKitchen 打 USB 烧录包、Ghidra 逆向、jadx-headless-mcp、apktool、platform-tools）与 `fxjl/scripts/` 的 100+ 编号脚本（解包/DTB 对比/镜像头校验/env 恢复/构建/审计）都是现成件，新项目脚本沿用编号流水线范式。

## 3. 过程方法上值得继承的（已写入 METHOD.md 第三节）

串口先行；单变量对照定因果；写入前联锁回读、写后整段比对；介质端侧哈希复验；先备份回滚再动手；HANDOFF 体例（已证实/推断分开、被推翻假设列表、证据位置与校验值清单）。

## 4. 遗留待办（与本项目相关）

- ~~fxjl 五篇未读完文档需补读~~——已完成（2026-11-29，E0015），见 §5。
- ~~SERIAL-PLAN.md 后 194 行未读~~——已逐字读完，要点已并入串口清单（2026-11-29 补充）。
- ~~GPU MP1 vs MP2 矛盾待本机日志复核~~——已更正为 MP1（2026-11-29，F0006 更正行，E0015）：OPTIMIZE.md §0 实测基线独立记为 Mali-G31 MP1（1 core）r0p0，与 64BIT-ANALYSIS.md 引内核日志的 MP1 一致；原 MP2 来自网络借用数据。最终确认仍待 2026-11-29 串口内核日志。

## 5. 补读五篇的关键收获（2026-11-29，E0015）

1. **VPU 解码栈全是 Amlogic 私有件，与 XNU 无现成接口**：硬解靠 `amvdec_*.ko` + `libOmx` + gralloc 的 UVM 分配器（DECODE-MATRIX §4–5），4K 还要靠内核二进制 patch（`dev_ion.c` 96 MiB 软上限→192 MiB，偏移 0x733294）。XNU 侧若要视频硬解，等于从零写 VPU 驱动——比 Mali GPU 的缺口更深，阶段 0 硬件输入表里应把 VPU 单列为“无现成路径”。
2. **Wi-Fi 有一条已验证可复现的自编驱动路**：8822cs.ko 用 LineageOS 4.9.337 源码树（提交 f90a00481e81）+ `/proc/config.gz` 配置 + clang 19.0.1 编出，vermagic 匹配、无需换内核（WIFI-BT-FIXED §1.3）；固件 `rtl8822cs_fw`/`rtl8822cs_config` 与蓝牙固件均已定位。对 XNU 的意义是驱动源码与固件 blob 的出处已明确，但 XNU 仍需自研驱动（F0010 网络缺口不变）。
3. **启动契约已完整，可直接进阶段 0 硬件输入表**：22 分区全表（ANALYSIS §2）、bootcmd 链与 `bootfromnand=1` 一次性开关、CE_FLASH 在 U-Boot 里是 `mmc 1:15`（十六进制，Part 21）、U-Boot **无 `fatwrite`**、串口命令须一条一条发（批量会被截断）、当前在用镜像即 192 MiB 版 losboot（md5 `3bbdac47…`，los96.img 为回滚）。
4. **串口今天最值得确认的一项（ANALYSIS §9 风险 #1）**：u-boot 可能按 32 位 cell 向 arm64 DTB 注入分区表——冷启动日志里找 `store` 层打印分区表的那几行对照。已加入串口清单第 6 项。
5. **散热基线**：空载 SoC 45.5 °C（OPTIMIZE），待机曾测 59.6/61.2 °C（ANALYSIS §0），首节流点 60 °C——无主动散热时上电采集限 1–2 分钟的清单要求与此一致。
6. **与移植无关、可排除的两项**：手机热点连不上是 WPA3-SAE/PMF 的框架策略冲突（非硬件问题，暂缓未修）；CEC 单播失败在电视（HKC X41Q）侧，盒子侧已就绪。
