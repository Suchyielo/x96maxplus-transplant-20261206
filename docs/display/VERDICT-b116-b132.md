# 显示线终局结论（b116–b132，2026-12-06）

本文件记录「在 X96max+（Amlogic S905X3 / SM1）上让 tvOS 出画面」这条支线的完整实测结论。
结论：**在当前厂商 bootloader 下不可执行**，且这是有证据的边界，不是猜测。

## 一、正面事实：厂商 U-Boot 确实会点亮显示

b127 串口原文（U-Boot 早期阶段）：

```
vpu: clk_level in dts: 7
vpu: vpu_power_on
vpu: set clk: 666667000Hz, readback: 666666667Hz(0x100)
vpu: vpu_module_init_config
vpp: vpp_init
vpp: vpp osd2 matrix rgb2yuv..............
hpd_state=1
edid preferred_mode is <NULL>[0]
[OSD]load fb addr from dts:/meson-fb
[OSD]load fb addr from dts:/fb
[OSD]set initrd_high: 0xdf800000
[OSD]fb_addr for logo: 0xdf800000
[CANVAS]addr=0xdf800000 width=3840, height=2160
[OSD]osd_hw.free_dst_data: 0,3839,0,2159
set hdmitx VIC = 97
config HPLL = 5940000
hdmitx phy setting done
```

即：VPU 上电、时钟 666 MHz（回读值 `0x100`）、OSD/CANVAS 指向 `0xdf800000` 3840×2160、
HDMI TX 起来（VIC 97 = 2160p60）、PHY 完成、HPD=1、EDID 读空（靠默认模式硬起）。

注意：`readback 0x100` 与我们内核 b119 读到的 `HHI_VPU_CLK_CNTL=0x100` **完全一致**，
说明从 U-Boot 到 XNU 之间没有人改过这个寄存器 —— 「时钟没开」从来不是问题。

## 二、负面事实：交接后显示通道关闭，且不可恢复

| 尝试 | 结果 | 轮次 |
|---|---|---|
| XNU 读 `0xff900000`（VPU 窗口） | 整机硬挂（无 panic 输出，总线 stall） | b116 / b126 / b129 |
| XNU 写 `0xffd01004`（复位控制器，解 VIU/VENC/VCBUS） | 整机硬挂 | b122b / b127 |
| XNU 读复位控制器 | 五个字全 0（`rst words: 00000000 ×5`） | b126 |
| **U-Boot 命令行**读 `0xff900000` / `0xff63c01bc`（HHI） | `Synchronous Abort, esr 0x96000010`（外部中止），随后整机复位 | b131 / b132 |
| **U-Boot 命令行**读复位控制器 | 全 0，与 XNU 一致 | b132 |
| **U-Boot 命令行**把 `0xdf800000` 涂成 1.5 MB 白带（`mw.l 0xdf800000 0xffffffff 0x5DC00`） | 写成功、回读全 `ffffffff`，**屏幕无任何变化** | b132 |

**结论**：进入命令行/交接前，bootloader 已经把显示关掉；此后 VPU 窗口对所有非安全上下文都不可访问
（连 U-Boot 自己的命令行都同步中止），而 DDR 里的帧缓冲已经没有引擎在扫描。

## 三、顺带纠正的三个错误模型

| 曾经以为 | 实测事实 | 依据 |
|---|---|---|
| G12A 的 VPU 隔离位在 `AO+0xE8` bit9 | SM1 的 iso 在 `AO+0xEC` bit8；`AO+0xE8` bit8 是 sleep | b120/b121 挂死 → `refs/meson-sm1.dtsi` 与 mainline 电源域核对 |
| 打开 `vpu_1`（`HHI_VPU_CLK_CNTL` bit24）就能让 VPU 可访问 | 该寄存器 `bit31` 才是最终时钟选择；实测 `0x100` → bit31=0，走 `vpu_0`，门本来就开。改 `vpu_1` 是动一棵未被选中的时钟树，**改动即挂** | b125 + `refs/g12a-clk.c` |
| SM1 的复位编号与 G12A 不同 | SM1 复用 G12A 编号（`meson-sm1.dtsi` 只 include `meson-g12-common.dtsi`，没有独立复位头） | `refs/meson-sm1.dtsi` |
| `env.img` 里 `fb_addr=0x3d800000` 是帧缓冲地址 | 那是环境变量静态值；运行时真值来自 DTS `/meson-fb` = **`0xdf800000`** | b124（`0x3d800000` 是活数据）vs b127 日志 |

## 四、为什么这条路对本机不成立（对照 UniXNU 官方要求）

UniXNU 显示移植文档（[porting/display](https://unixnu.com/zh/porting/display)）把前置条件写得很明确：

> 构建集成后的 UEFI 固件，确认菜单显示正确。将 GOP 参数和帧缓冲范围与固件内存映射、板级 DTS 对照，
> **在内核交接期间保留当前扫描缓冲区**。

XNU 侧的 `GopFramebuffer`（`NativeLegacyDisplay` / `NativeGOPPresenter`）只从 `PE_current_console` 取帧缓冲，
即依赖固件 GOP 交接。本机两条前提都缺：

1. 没有 UEFI GOP（启动链是厂商 U-Boot → `uxcfg2` → `bootm`，DarwinBoot 里 `video base=0x0`）；
2. 厂商 bootloader 不保留扫描（b132 已证）。

## 五、还剩的三条路

| 路径 | 内容 | 代价/风险 |
|---|---|---|
| **A** 替换或补丁厂商 U-Boot | 从 `mmcblk0boot0` 的 FIP（BL2/BL30/BL31/BL32/BL33）反汇编，改 vout 关闭逻辑，重打包回 eMMC | 大；有变砖风险（boot0 有备份，恢复概率较高） |
| **B** 换一台有 mainline U-Boot + EDK2/UEFI 的 Amlogic 机器 | 直接走 UniXNU 官方路径（固件提供 GOP 并保持扫描） | 需购机；一次到位 |
| **C** 放弃显示 | 保留已完成的用户态移植与持久化成果 | 盒子仅串口可用 |

## 六、相关产物

- 计划与寄存器表：`HDMI-PORT-PLAN.md`、`HDMI-REFS.md`
- 参考源码分析（含上述纠错）：`REFS-ANALYSIS.md`
- 第三方镜像对照：`TWILIGHT-IMAGE-ANALYSIS.md`
- 本机厂商固件分析：`../../analysis/vendor/README.md`
- 日志：`../../logs/session-2026-12-06/`
