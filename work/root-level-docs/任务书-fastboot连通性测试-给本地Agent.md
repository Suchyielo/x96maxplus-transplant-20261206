# 任务书：X96max+ U-Boot fastboot 连通性测试

发给：运行在老板电脑（lingling，Windows 11）上的 AI agent
日期：2026-11-29
总原则：**只读测试**。只查询、不写入：PC 侧只许用 `fastboot devices` / `fastboot getvar` 查询命令和 `fastboot continue` / `fastboot reboot` 退出命令；**严禁** `flash`、`erase`、`oem`、`set_active`、`update` 等任何写命令。盒子侧只许在 U-Boot 提示符下运行 `fastboot` 这一条命令进入 fastboot 模式，不运行其他命令。

## 1. 背景与要回答的问题

- 对象：X96max+ 电视盒子（S905X3），主板在机壳外，UART 已接电脑 COM3（CH340，115200 8N1）。进 U-Boot 提示符的方法已在今天早些时候验证成功（见第 3 节步骤）。
- 已知（2026-11-29 串口阶段 B 实测）：这台盒子的 U-Boot 2015.01 里 **fastboot 命令存在**（`fastboot - use USB Fastboot protocol`）。
- 已知（老板 2026-11-28 在 Android 系统内的实测，记录在 LOS24BF 问题清单）：公对公线插 **USB 2.0 口** 时，Android 的 UDC `ff400000.dwc2_a` 一直 `not attached`，Windows 无设备出现；**USB 3.0 口（dwc3）在 Android 内核里被强制 host-only**（`dr_mode forced to host`）。据此 Android 下 USB ADB 不可用。
- **但 U-Boot 是另一套 USB 栈**：它每次开机都主动探测 USB 烧录连接（串口日志有 `InUsbBurn / noSof` 行），且 fastboot 命令已编入。Android 侧的否定结论不能直接套到 U-Boot 侧。
- 本任务要回答的问题只有一个：**在 U-Boot 的 fastboot 模式下，电脑能不能通过某个 USB 口枚举到这台盒子（`fastboot devices` 有输出）？** 这个结果决定后续移植工作能否用 UniXNU 的标准 Stage 1 测试路径（`fastboot boot` 内存启动），所以“哪个口、什么现象”都要如实记录，失败也是有效结论。

## 2. 准备

- **公对公 USB 线（A-A）一根**：老板有，2026-11-28 用过。没有这根线就先停下来报告老板，不要开始。
- PC 侧工具：用老板现成的 platform-tools：`D:\opoocode\X96max+\tools\platform-tools\fastboot.exe`。先单独运行一次 `fastboot --version` 确认可用，把输出留档。
- 串口抓取：沿用阶段 B 已验证的方法（你上次的 `uboot-phaseb.ps1` 模式：开 COM3 记录 → 上电 → 见 `Hit Enter` 行发回车 → 检出提示符 `g12a_u212_v1#`）。本次日志建议文件名：`D:\caogao\serial-20261129-fastboot-test.log`，另配一份 meta/说明同前。
- 两个 USB 口都要试，顺序：**先 USB 2.0 口，后 USB 3.0 口（蓝口）**。每个口一轮完整的“上电→进提示符→进 fastboot→PC 查询→退出→断电”。

## 3. 每一轮的步骤（每个口各一轮）

1. 公对公线：一端插本轮要测的盒子 USB 口，另一端插电脑任意 USB 口。
2. 开始串口记录；给盒子上电；按已验证的方法进 U-Boot 提示符 `g12a_u212_v1#`。
3. 在提示符下只发一条命令：`fastboot`（回车）。此后串口可能打印 fastboot 相关行，也可能安静等待，都属正常，照实记录。
4. 在电脑上依次运行（输出全部留档）：
   - `fastboot devices`（等最多约 20 秒）
   - 若有设备出现：再运行 `fastboot getvar all`（纯查询）
   - 若 `fastboot devices` 为空：打开设备管理器看是否有新出现的未知设备或其他设备变化；若有，记下其“硬件 Id”（如 VID/PID），不要装驱动、不要做其他处理。
5. 退出 fastboot（三选一，按实际情况）：
   - 查到了设备：PC 侧运行 `fastboot continue`（盒子会继续正常启动进系统，串口日志能看到完整启动，正好留档），然后断电。
   - 没查到设备：直接请老板断电结束本轮（fastboot 模式下断电安全）。
6. 换另一个 USB 口，重复 1–5。

注意事项：

- **发热纪律**：fastboot 模式仍在 U-Boot 内，SoC 无温控。每一轮从上电到断电控制在 3 分钟内；散热片烫到不能持续触碰就立即断电冷却。
- 两轮之间把公对公线从盒子口拔下再插另一个口，**不要带电插拔 UART 线**（USB 线可以按步骤插拔）。
- 若某轮连提示符都没进去（回车没打中），断电重来该轮即可，最多重试 2 次；仍不行就在说明里注明，继续下一轮或结束报告。
- 若 `fastboot` 命令本身报错（如 Unknown command，与阶段 B 的 help 结果矛盾），原样记录并结束，不要尝试其他命令。

## 4. 禁止事项（硬约束）

- PC 侧 fastboot 只许：`devices`、`getvar`、`continue`、`reboot`。其余子命令（flash / erase / oem / set_active / flashing / update / boot 等）**一律禁用**——本任务只测连通性，不启动任何镜像。
- 盒子侧除 `fastboot` 外不运行任何 U-Boot 命令；不 setenv/saveenv、不写分区、不改启动项。
- PC 上不装驱动、不装 Amlogic USB Burning Tool、不改系统设置；发现驱动问题只记录硬件 Id。
- 3.3V 始终不接（UART 保持现状）。

## 5. 交付物（完成后交给老板）

1. **串口日志**（两轮的完整原始输出，未删改）：`D:\caogao\serial-20261129-fastboot-test.log`（两轮放一个文件并在 meta 里标清分界，或每轮一个文件，后缀 -usb2 / -usb3）。
2. **PC 侧输出记录**（txt 即可）：每轮的 `fastboot --version`（一次即可）、`fastboot devices`、`fastboot getvar all`（如有）的**原文输出**；设备管理器观察结果（有无新设备、硬件 Id）。
3. **简短过程说明**：每个口的结果（枚举到 / 未枚举到 / 枚举到但驱动缺失）、盒子侧进 fastboot 后串口打印了什么、每轮耗时、有无异常（发热、报错、复位）。

## 6. 结果判读（供你写说明时参考，正式分析由老板和 Muse 做）

- `fastboot devices` 列出设备 = 该口在 U-Boot 下 device 模式连通，后续可走 `fastboot boot` 测试路径（但本任务不许试）。
- 设备管理器出现新设备但 `fastboot devices` 为空 = 电气层可能通、驱动层缺失，硬件 Id 是关键证据。
- 两个口都无任何设备出现 = U-Boot fastboot 在本机不可用（与 Android 侧结论一致），后续移植要另找 Stage 1 测试路径（如 cfgload 链，本机已验证可用）。
