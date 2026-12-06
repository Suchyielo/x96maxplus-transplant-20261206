# SM1 显示移植 — 参考源码索引与提取数据

配套：`HDMI-PORT-PLAN.md`（阶段计划）。本文件记录**已下载的参考实现**与从中提取的**可直接编码的值**。

---

## 1. 源码清单（`C:\caogao1\analysis\refs\`）

| 文件 | 大小 | 提供什么 |
|---|---|---|
| `meson_dw_hdmi.c`（U-Boot 2025.01） | 14 KB | **最小可移植路径**：G12A 的 HHI/TOP 初始化、PHY 档位、三次 PHY 复位、HPD 轮询 |
| `dw_hdmi.c`（U-Boot 2025.01） | 28 KB | DW-HDMI 核：EDID/DDC、TMDS、色彩空间、AVI InfoFrame、加扰 |
| `meson_vpu.c`（U-Boot 2025.01） | 5 KB | 帧缓冲落位与 `setup_plane/venc/vclk` 调用顺序 |
| `meson_vclk.c`（Linux mainline） | 33 KB | **HDMI PLL 参数表 + vclk_setup（G12A 分支完整）** |
| `meson_dw_hdmi.c`（Linux mainline） | 25 KB | glue 全貌：HHI 时钟、`HDMITX_TOP_G12A_OFFSET=0x8000`、SCDC、RXSENSE |
| `meson_venc.c`（Linux mainline） | 58 KB | **VENC 时序编码表**（`meson_hdmi_encp_mode_1080p60` 等全部模式） |
| `meson_viu.c`（Linux mainline） | 16 KB | VIU/OSD1 与 VPP 色彩矩阵寄存器 |
| `meson_registers.h` | 69 KB | 全部寄存器偏移与位域（移植时的字典） |
| `meson_venc.h` | 2 KB | VENC 结构体与模式标签 |

来源链接：
- U-Boot：https://sources.debian.org/data/main/u/u-boot/2025.01-3.2/drivers/video/meson/
- Linux mainline（可通过同一镜像取任意文件）：https://git.zx2c4.com/laptop-kernel/plain/drivers/gpu/drm/meson/

---

## 2. 1080p60（148.5 MHz）的完整时钟参数（`meson_vclk.c`）

```c
[MESON_VCLK_HDMI_148500] = {
    .pll_freq    = 2970000000,   /* HDMI PLL */
    .phy_freq    = 1485000000,   /* TMDS 1.485 Gbps/lane */
    .vclk_freq   = 148500000,
    .venc_freq   = 148500000,
    .pixel_freq  = 148500000,
    .pll_od1 = 1, .pll_od2 = 2, .pll_od3 = 2,
    .vid_pll_div = VID_PLL_DIV_5,
    .vclk_div = 1,
}
```

---

## 3. HDMI PLL 寄存器（HHI `0xff63c000`）

| 偏移 | 名称 | 备注 |
|---|---|---|
| `0x320` | `HHI_HDMI_PLL_CNTL` | `BIT(30)` = EN；G12A 锁定位为 `HDMI_PLL_LOCK_G12A` |
| `0x324` | `CNTL2` | |
| `0x328` | `CNTL3` | |
| `0x32C` | `CNTL4` | |
| `0x330` | `CNTL5` | |
| `0x334` | `CNTL6` | |
| `0x338` | `CNTL7` | G12A 新增 |

G12A 写序（CVBS 路径示例，同族可作参考）：

```
CNTL=0x1a0504f7  CNTL2=0x00010000  CNTL3=0x00000000  CNTL4=0x6a28dc00
CNTL5=0x65771290 CNTL6=0x39272000  CNTL7=0x56540000
CNTL=0x3a0504f7  CNTL=0x1a0504f7
→ 轮询锁定位
```

---

## 4. 1080p60 的 VENC 时序（`meson_hdmi_encp_mode_1080p60`）

| 字段 | 值 | 字段 | 值 |
|---|---|---|---|
| `dvi_settings` | `0x1` | `video_mode` | `0x4040` |
| `video_mode_adv` | `0x18` | `video_prog_mode` | `0x100` |
| `video_filt_ctrl` | `0x1052` | `yfp1_htime` | 140 |
| `yfp2_htime` | 2060 | `max_pxcnt` | 2199 |
| `hspuls_begin` | 2156 | `hspuls_end` | 44 |
| `hspuls_switch` | 44 | `vspuls_begin` | 140 |
| `vspuls_end` | 2059 | `vspuls_bline` | 0 |
| `vspuls_eline` | 4 | `havon_begin` | 148 |
| `havon_end` | 2067 | `vavon_bline` | 41 |
| `vavon_eline` | 1120 | | |

---

## 5. PHY 与 TOP 的初始化值（`meson_dw_hdmi.c`，G12A 分支）

| 项目 | 值 |
|---|---|
| `HHI_MEM_PD_REG0`（`0x100`） | `0xff << 8` = HDMITX MEM 掉电位 → 清零即上电 |
| `HHI_HDMI_CLK_CNTL`（`0x1cc`） | `0xffff → 0x100`（使能 HDMI 时钟门） |
| TOP 块基址 | `0xff600000 + 0x8000 + (addr << 2)`（G12A 直写） |
| DWC 块访问 | `ADDR(0x10)` 写两次 → `DATA(0x14)` 读两次 / 写一次 |
| `HDMITX_TOP_SW_RESET` | `0`（解复位） |
| `HDMITX_TOP_CLK_CNTL` | `0xff` |
| `HDMITX_TOP_BIST_CNTL` | `BIT(12)`（正常输出到 PHY） |
| TMDS 图案 | `PTTN_01/23 = 0x001f001f` → `CNTL=1` → 20 ms → `CNTL=2` |
| HPD | 轮询 `HDMITX_TOP_STAT0`，1 s 超时 |
| `PHY_CNTL1` | `0xf = 0xf`（reset）→ 2 ms → `0xf = 0xe`（unreset），连续 3 次 |
| PHY 档位（<297 MHz，含 1080p60） | `CNTL0=0x33eb4242`、`CNTL3=0x2ab0ff3b`、`CNTL5=0x00000003` |

---

## 6. 移植时的映射表

| 参考实现 | 我们的目标文件 | 说明 |
|---|---|---|
| `meson_dw_hdmi_phy_init()` + `meson_dw_hdmi_probe()` | 新 kext `MesonHdmi.cpp`（S0–S2） | HHI/TOP/PHY/HPD |
| `dw_hdmi.c` 的 `dw_hdmi_init/phy_init/enable` | 同 kext（S2–S4） | 核初始化、EDID、模式设置 |
| `meson_vclk.c` 的 `meson_vclk_setup()` | 同 kext（S4） | PLL 与 vclk |
| `meson_viu.c` + `meson_venc.c` | 新 kext `MesonVpu.cpp`（S5） | OSD1/canvas/VENC/DPI |
| `meson_vpu.c`（U-Boot）的帧缓冲落位 | `MesonVpu.cpp` | 帧缓冲物理地址与大小 |
