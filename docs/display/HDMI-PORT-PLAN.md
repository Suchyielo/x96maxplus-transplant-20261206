# SM1（S905X3）显示点亮移植计划

> ## 终局结论（b116–b132 实测，2026-12-06）
>
> 本机的厂商 U-Boot **确实会把 VPU/HDMI 完整点亮**：
> `vpu: vpu_power_on` / `set clk: 666667000Hz, readback 0x100` / `[CANVAS]addr=0xdf800000 width=3840, height=2160`
> / `set hdmitx VIC = 97` / `hdmitx phy setting done` / `hpd_state=1`（EDID 读空）。
>
> **但它随后把显示关掉**，于是：
>
> | 尝试 | 结果 | 轮次 |
> |---|---|---|
> | XNU 读 `0xff900000`（VPU） | 整机硬挂（无 panic，总线 stall） | b116 / b126 / b129 |
> | XNU 写 `0xffd01004`（复位控制器） | 整机硬挂 | b122b / b127 |
> | **U-Boot 命令行**读 `0xff900000` / `0xff63c01bc` | `Synchronous Abort, esr 0x96000010` | b131 / b132 |
> | **U-Boot 命令行**把 `0xdf800000` 涂成 1.5 MB 白带 | **屏幕无任何变化** → 扫描已停 | b132 |
> | 固件 `env.img` 的 `fb_addr=0x3d800000` | 是静态假值，运行时真值是 DTS `/meson-fb` = `0xdf800000` | b124 / b129 |
>
> ### 因此 S1–S6 在当前 bootloader 下不可执行
>
> 显示器驱动只有两条入口：**能访问 VPU 寄存器**，或**bootloader 替你保留扫描**。本机两者都不给：
> 前者被 U-Boot 交接前的下电/隔离挡住（连 U-Boot 自己的命令行都 Synchronous Abort），后者被"关显示"挡住。
>
> 推进只有三条路：
> 1. **替换或补丁厂商 U-Boot**：无源码，需从 `mmcblk0boot0`（FIP：BL2/BL30/BL31/BL32/BL33）反汇编并重打包，风险与工作量都大；
> 2. **换一台有 mainline U-Boot + EDK2/UEFI 的 Amlogic 机器**：UniXNU 官方显示流程的前提就是"固件提供 GOP 并在交接期间保留扫描"（`docs/zh/porting/display.md`）；
> 3. **放弃显示**，保留已完成的用户态移植与持久化成果。
>
> 参考：[UniXNU 显示移植文档](https://unixnu.com/zh/porting/display)、[GopFramebuffer](https://github.com/UniXNU/GopFramebuffer)。

依据：twilight 镜像拆解（`TWILIGHT-IMAGE-ANALYSIS.md`）+ U-Boot G12A DW-HDMI/VPU 源码（已下载到 `refs/`）
+ 本机实测（b116 VPU 访问挂总线、b117 HHI/AOBUS 可读）

---

## 0. 为什么不能照抄 twilight 的 HDMI 代码

| | twilight（S905X5M / s7d） | 我们（S905X3 / SM1-G12A） |
|---|---|---|
| HDMI 控制器 | `amlogic,amhdmitx-s7d`（厂商自研块，寄存器分组 TOP/CLKCTRL/ANACTRL/PWRCTRL + VCBUS） | `amlogic,meson-g12a-dw-hdmi`（**Synopsys DW-HDMI 核**，基址 `0xff600000`） |
| 访问方式 | 厂商寄存器 | G12A：TOP 块在 `ioaddr + 0x8000 + (addr<<2)` 直写；DWC 块经 `0x10/0x14/0x18` 间接 |
| 可移植性 | ❌ 寄存器序列不同 | ✅ U-Boot/Linux 的 meson DW-HDMI 驱动与我们**同 IP 同代** |

结论：**参考对象换成 U-Boot `meson_dw_hdmi.c` + `dw_hdmi.c` + Linux DRM 的 meson VPU 部分**，
twilight 只借"架构"（启动参数给几何、sysctl 调试面、HFS+ 做 /var），不借代码。

---

## 1. 寄存器表（G12A/SM1，可直接实现）

### 1.1 HHI（`0xff63c000`，已验证可读）

| 偏移 | 名称 | 用途 |
|---|---|---|
| `0x100` | `HHI_MEM_PD_REG0` | bit 8..15 = HDMITX MEM 掉电位，清零即上电 |
| `0x1cc` | `HHI_HDMI_CLK_CNTL` | `0xffff → 0x100`：使能 HDMI 时钟门 |
| `0x3a0` | `HHI_HDMI_PHY_CNTL0` | PHY 速率档位（按像素时钟选值） |
| `0x3a4` | `HHI_HDMI_PHY_CNTL1` | PHY 使能/复位/反相：`0xf=0xf`(reset) → `0xf=0xe`(unreset)；`0x0390<<16` |
| `0x3a8` | `HHI_HDMI_PHY_CNTL2` | — |
| `0x3ac` | `HHI_HDMI_PHY_CNTL3` | PHY 档位配套值 |
| `0x3b0/0x3b4` | `HHI_HDMI_PHY_CNTL4/5` | G12A 需要 CNTL5 |

### 1.2 HDMI TX TOP 块（`0xff600000 + 0x8000 + addr*4`）

| addr | 名称 | 初值 |
|---|---|---|
| `HDMITX_TOP_SW_RESET` | 软复位 | `0`（解复位） |
| `HDMITX_TOP_CLK_CNTL` | 内部时钟 | `0xff`（pix/tmds/spdif/i2s/cec 全开） |
| `HDMITX_TOP_BIST_CNTL` | 输出选择 | `BIT(12)` 正常输出到 PHY |
| `HDMITX_TOP_TMDS_CLK_PTTN_01/23` | TMDS 测试图案 | `0x001f001f`，再 `CNTL=1` → 20 ms → `CNTL=2` |
| `HDMITX_TOP_STAT0` | **HPD 状态** | 轮询 1 s 判断显示器是否在线 |

### 1.3 DW-HDMI DWC 块（经 `0x10/0x14/0x18` 间接，ADDR 写两次）

EDID（DDC）、TMDS 配置、色彩空间、加扰都在这里，由 `dw_hdmi.c` 的 `dw_hdmi_init/phy_init/enable` 完成。

### 1.4 PHY 档位（G12A 分支，像素时钟）

| 像素时钟 | PHY_CNTL0 | PHY_CNTL3 | PHY_CNTL5 |
|---|---|---|---|
| ≥371.25 MHz | `0x37eb65c4` | `0x2ab0ff3b` | `0x0000080b` |
| ≥297 MHz | `0x33eb6262` | `0x2ab0ff3b` | `0x00000003` |
| <297 MHz（**1080p60 = 148.5 MHz**） | `0x33eb4242` | `0x2ab0ff3b` | `0x00000003` |

---

## 2. 分阶段实施（每阶段一次开机可验证）

| 阶段 | 内容 | 验证方式 | 预计 |
|---|---|---|---|
| **S0** | 电源域 + 时钟门：HHI_MEM_PD_REG0 清 HDMITX 位、HHI_HDMI_CLK_CNTL=0x100、VPU 时钟门；随后 `display-probe=3` 读 VPU | 日志出现 `display vpu 0xff900000: …` 且**不挂机** | 1 次开机 |
| **S1** | TOP 块初始化 + HPD：SW_RESET=0、CLK_CNTL=0xff、轮询 `STAT0` | 日志 `hdmi: hpd=%u`（0/1） | 1 次开机 |
| **S2** | DW-HDMI 核 init + PHY（按 148.5 MHz 档位）+ 三次 PHY reset | 日志 `hdmi: phy locked`（读 PHY 状态位） | 1 次开机 |
| **S3** | DDC/EDID 读取（`dw_hdmi_read_edid`）| 日志打印显示器 EDID 头（厂商/分辨率） | 1–2 次 |
| **S4** | 模式设置：dw_hdmi_enable(1080p60) + VPU VENC/DPI 时序 | 显示器**出现画面/信号** | 2–3 次 |
| **S5** | VPU OSD 扫描 DRAM 帧缓冲 + 交 XNU（`fbwidth/fbheight` 或 ADT `video-*`） | 屏幕出现纯色/测试图 | 2 次 |
| **S6** | 接 `NativeGOPPresenter`/自研 IOMobileFramebuffer → 锁屏 | 看到 tvOS 界面 | 2–3 次 |

合计 **8–13 次开机**，其中 S0–S2 只需一次构建（同一内核用不同 `hdmitx=` 参数分级验证，
照 twilight 的 sysctl 调试面思路做）。

---

## 3. 要移植的代码清单

| 来源 | 文件 | 行数 | 作用 |
|---|---|---|---|
| U-Boot | `refs/meson_dw_hdmi.c` | 400 | HHI/TOP 初始化、PHY 档位、HPD、挂接 DW 核 |
| U-Boot | `refs/dw_hdmi.c` | ~900 | DW-HDMI 核：EDID/DDC、TMDC、色彩、加扰、模式表 |
| Linux DRM | `meson_viu.c`/`meson_vpp.c`/`meson_venc.c`/`meson_osd*_regs.h` | ~2500 | VPU 侧：VIU/OSD/VPP/VENC/DPI 时序（U-Boot 版被精简，需要 Linux 版补全） |
| 本机 | `MesonMmc.cpp` 的 `mapPhys` 模式 | — | 直接映射 HHI/HDMI/VPU 窗口的写法 |

---

## 4. 与 twilight 的架构对照（借架构不借代码）

| 做法 | twilight | 我们 |
|---|---|---|
| 帧缓冲几何 | 启动参数 `fbwidth/fbheight` | 同样走启动参数（或 ADT `video-*`），不依赖 GOP |
| 调试面 | `kern.hakios_hdmitx_{cmd,dump,bootdump}` sysctl | 做 `hdmitx=<level>` 分级 + `hdmitx-dump` |
| /private/var | HFS+ 独立分区（journaled, case-sensitive） | 待评估：需内核有 HFS+；否则仍走 APFS 独立卷 |
| 驱动分发 | 注入层（driver/plist/bundle） | 可后续借鉴，当前预链接即可 |

---

## 5. 立即可执行的第一步（S0）

在现有驱动里加：

1. `hhi_update_bits(0x100, 0xff<<8, 0)` —— HDMITX MEM 上电；
2. `hhi_write(0x1cc, 0x100)` —— HDMI 时钟门；
3. 若 `hdmitx>=1`：`display-probe=3` 读 VPU 8 个寄存器（上一轮会挂机，此步用于验证电源/时钟是否足够）；
4. 日志：`hdmi: mempd=%08x clk=%08x vpu=%08x…`

失败模式明确：仍挂机 → 电源域（`pwrc`）没开；能读 → 继续 S1。
