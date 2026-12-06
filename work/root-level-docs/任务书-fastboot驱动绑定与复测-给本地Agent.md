# 任务书：为 X96max+ fastboot 设备绑定 WinUSB 驱动并复测

发给：运行在老板电脑（lingling，Windows 11）上的 AI agent
日期：2026-11-29
背景一句话：上一轮已实测确认（E0018/F0015）盒子在 U-Boot fastboot 模式下能被 PC 枚举为 `USB\VID_18D1&PID_0D02`，但 Windows 无驱动（Code 28），`fastboot devices` 为空。老板已批准装驱动，并已把 **Zadig 2.9** 放在 `D:\caogao\zadig-2.9.exe`。本任务：用 Zadig 只给这一个设备绑定 WinUSB，然后复测。

## 1. 范围与硬约束

- **只给 VID_18D1 / PID_0D02 这一个设备装 WinUSB 驱动**。Zadig 里选中设备后，必须核对界面显示的 USB ID 是 `18D1` / `0D02` 才能点安装；对不上就停下报告。
- **绝对不要动 CH340**（VID_1A86 / PID_7523，那是串口，动了就断联），也不要给任何其他设备装/换驱动。
- 盒子侧仍只发 `fastboot` 一条 U-Boot 命令；PC 侧 fastboot 仍只许 `devices`、`getvar`、`continue`、`reboot`，**严禁** flash/erase/oem/boot 等写或启动命令。
- 不装 Zadig 以外的任何软件；不改其他系统设置。
- 串口：CH340 现在是 **COM5**（115200 8N1），沿用上一轮的 `fastboot-round.ps1` 模式（开记录 → 上电 → 见 `Hit Enter` 发回车 → 检出 `g12a_u212_v1#` → 发 `fastboot`）。

## 2. 顺序（关键：先把 Zadig 备好，再给盒子上电，压缩 U-Boot 停留时间）

### 准备阶段（盒子不上电）

1. 运行 `D:\caogao\zadig-2.9.exe`（会弹 UAC，请老板点“是”）。
2. Zadig 菜单 **Options → 勾选 List All Devices**。先不要选任何设备。
3. 打开串口记录（COM5），日志建议 `D:\caogao\serial-20261129-fastboot-driver.log`，meta 同前。
4. 公对公线先插好电脑端，盒子端先不插（盒子靠这根线 USB 供电，插上即上电）。

### 第 1 轮：绑驱动

5. 把公对公线插进盒子 **USB 3.0 蓝口**（上一轮验证只有蓝口通；黑口不用试）→ 盒子上电 → 串口按既定方法进提示符 → 发 `fastboot`。
6. 切到 Zadig：下拉列表里找 USB ID 为 `18D1 0D02` 的条目（名字可能显示为未知/Android/fastboot 之类，以 USB ID 为准），选中它，**再次核对界面上的 VID/PID 数字**。
7. 目标驱动保持默认的 **WinUSB**，点 **Install Driver**（无驱动时按钮即此字样），等它报成功。记下 Zadig 显示的驱动版本。
8. 回到命令行（platform-tools 在 `D:\opoocode\X96max+\tools\platform-tools\`）：
   - `fastboot devices`：若列出设备，继续下一步；若仍为空，不在本轮纠缠，直接断电，走第 2 轮（驱动已装好，重新枚举后通常即可）。
   - `fastboot getvar all`：**原文留档**（Amlogic 的实现可能只回少数字段或直接 FAILED，照实记录，这本身就是数据）。
   - `fastboot continue`：让盒子继续正常启动（串口能看到完整启动即为控制通道双向可用的证据），随后断电。
9. **发热纪律**：fastboot 模式在 U-Boot 内无温控，本轮从上电到断电控制在 **4 分钟内**；若 Zadig 安装卡住超过这个时间，先拔线断电、冷却，驱动大概率已装上，直接走第 2 轮复测。

### 第 2 轮：复测确认（仅当第 1 轮没测完时需要）

10. 冷却片刻后重复上电 → 提示符 → `fastboot`，然后只跑 `fastboot devices` 和 `fastboot getvar all`，再 `fastboot continue` 或断电。本轮不需要再开 Zadig。

## 3. 交付物（完成后交给老板）

1. **串口日志**：`D:\caogao\serial-20261129-fastboot-driver.log`（含 meta），原始未删改。
2. **PC 侧记录**（txt）：Zadig 操作要点（选中的设备名与 USB ID、驱动类型 WinUSB、安装结果与版本）、每轮 `fastboot devices` 与 `fastboot getvar all` 的**原文输出**、装完后设备管理器里该设备的状态（Problem Code 是否消失、归到哪类设备下）。
3. **简短过程说明**：哪一轮测通的、getvar 回了什么、耗时、有无异常。

## 4. 判读参考（正式分析由老板和 Muse 做）

- `fastboot devices` 列出设备 + `continue` 能让盒子启动 = UniXNU Stage 1 的标准测试通道（`fastboot boot`）已具备连通前提（本任务仍不许试 boot）。
- 绑了 WinUSB 后 `devices` 仍为空 = 记录 Zadig 报告的驱动状态与设备管理器状态后结束，不要换其他驱动方案（如 libusbK）再试，等老板和 Muse 定。
- Zadig 里找不到 `18D1 0D02` 条目 = 先确认 List All Devices 已勾、盒子确实在 fastboot 模式（串口有 `g_dnl_register` 行与 USB RESET 行），仍找不到就断电报告，不要点其他设备。
