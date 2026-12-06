# refs/ 源码分析：还能确认什么、还差什么、如何少开机

分析对象：`C:\caogao1\analysis\refs\`（U-Boot meson video 3 份 + Linux meson DRM 6 份 + G12A/SM1 dtsi + g12a clk + pwrc）
结论先说：**能少测**。从"每步一次开机"压缩到 **1 次探针（b122，已含复位状态打印）+ 1 次完整 S4/S5 构建**。

---

## 一、已经由实测 + 源码共同锁定的前提

| 前提 | 实测值（本机） | 源码依据 | 结论 |
|---|---|---|---|
| HDMITX 内存掉电 | `HHI_MEM_PD_REG0(0x100)=0x3ffc00f3`，bit15:8 = 0 | `meson-ee-pwrc.c`：`VPU_HHI_MEMPD(HHI_MEM_PD_REG0)` 掩码 GENMASK(15,8) | **已上电** |
| HDMITX 时钟 | `HHI_HDMI_CLK_CNTL(0x1cc)=0x100` | `meson_dw_hdmi.c`：`0xffff → 0x100` | **已开** |
| HDMI PLL | `0x320=0xdb1004f7`（bit31/30 置位） | `meson_vclk.c`：`HDMI_PLL_LOCK` | **已锁**（固件配过） |
| VPU 主时钟 | `HHI_VPU_CLK_CNTL(0x1bc)=0x100`，gate=bit8 | `g12a.c`：`vpu_0` gate `.bit_idx = 8` | **已开** |
| VAPB 桥时钟 | `HHI_VAPBCLK_CNTL(0x1f4)=0x40000101`，gate=bit8 | `g12a.c`：`vapb_0` gate `.bit_idx = 8` | **已开** |
| VPU 内存掉电 | `VPD0(0x104)=0`、`VPD1(0x108)=0`、`VPD2(0x134)=0` | `meson-ee-pwrc.c` SM1 列表 | **已上电** |
| SM1 电源域 | `AO_E8=0xfffdfeff` → **bit8=0**；`AO_EC=0xfffdfeff` → **bit8=0** | `SM1_EE_PD(8)`：sleep=AO 0xE8 bit8，**iso=AO 0xEC bit8**（G12A 是 0xE8 bit9） | **域是开的、未隔离** |

**推论**：b120/b121 里"清 sleep/ISO"其实是无操作（值本来就对）。b121 之后读 VPU 仍 panic，说明卡点**不在电源域**。
唯一还没被观测的环节 = **复位控制器**（b121 跳过了、b120 因映射越界而 panic）。

### 我在 b122 里漏掉的 SM1 差异

`meson-ee-pwrc.c` 的 SM1 VPU 内存掉电列表比 G12A 多两个寄存器：

```
SM1: VPU_MEMPD(HHI_VPU_MEM_PD_REG0/1/2/3)  → 0x104 / 0x108 / 0x134 / 0x10C
     + HHI_VPU_MEM_PD_REG4 的 4 组 2-bit → 0x110
     + VPU_HHI_MEMPD(HHI_MEM_PD_REG0)  → 0x100 bits15:8
```

b122 只清了 `0x104/0x108/0x134`，**漏了 `0x10C` 与 `0x110`**。已补（b122b）。

---

## 二、refs 能一次性给出的实现清单（S4/S5 不必再试错）

### 2.1 时钟与 PLL（`meson_vclk.c`）

| 函数 | 行 | 作用 |
|---|---|---|
| `meson_vclk_set()` | 828 | 顶层：按 `MESON_VCLK_HDMI_*` 索引设置 PLL/vclk/venc |
| `meson_hdmi_pll_generic_set()` | 744 | HDMI PLL 写序（G12A 有 CNTL7） |
| `meson_hdmi_pll_set_params()` | 490 | PLL 参数编码 |
| `meson_vid_pll_set()` | 134 | vid_pll 分频 |

1080p60 参数（已抄录于 `HDMI-REFS.md` §2）：`pll_freq=2970M, phy=1485M, vclk/pixel=148.5M, od1=1, od2=2, od3=2, vid_pll_div=5, vclk_div=1`

### 2.2 VENC 时序（`meson_venc.c`）

| 函数 | 行 | 说明 |
|---|---|---|
| `meson_venc_hdmi_mode_set()` | 950 | HDMI 模式编程入口 |
| `meson_hdmi_encp_mode_1080p60` | 649 | **1080p60 的 18 个字段值**（见 `HDMI-REFS.md` §4） |
| `meson_venc_hdmi_supported_vic()` | 881 | VIC 表（按显示器 EDID 选模式） |

### 2.3 VPU/OSD（`meson_viu.c`）

| 函数 | 行 | 说明 |
|---|---|---|
| `meson_viu_osd1_reset()` | 315 | OSD1 复位序列 |
| `meson_viu_set_g12a_osd1_matrix()` | 81 | G12A 的色彩矩阵（与 GX 不同） |
| `meson_viu_g12a_enable_osd1_afbc()` | 361 | AFBC 压缩（可先用非 AFBC 的线性 canvas） |

### 2.4 DW-HDMI（`meson_dw_hdmi.c` + `dw_hdmi.c`）

| 函数 | 行 | 说明 |
|---|---|---|
| `meson_dw_hdmi_init()` | 598 | HHI 时钟 + TOP 块 + HPD |
| `dw_hdmi_phy_init()` | 358 | PHY 初始化 + 三次复位 |
| `meson_hdmi_phy_setup_mode()` | 278 | 按像素时钟选 PHY 档位（1080p60 → `0x33eb4242/0x2ab0ff3b/0x00000003`） |
| `meson_dw_hdmi_reg_read/write()` | 541/552 | G12A 直写（+0x8000）与间接（ADDR/DATA）两条路径 |

---

## 三、如何把开机次数压到 2 次

| 次 | 卡片 | 目的 | 一次拿到的信息 |
|---|---|---|---|
| 1 | **b122b**（本轮） | 读复位状态 + 一次 VPU 读尝试 | `vpu rst:` 5 个字（复位是否 assert）、VPU 可读性、panic 与否 |
| 2 | **S4/S5 完整构建**（按 §2 的表一次性写完：VENC/DPI 时序 + OSD canvas + 帧缓冲 + 交 XNU） | 直接要画面 | 出画面即成功；若 panic，pc 精确指向第一个错的寄存器 |

**判据分支**（b122b 之后）：

| `vpu rst:` 显示 | 下一步 |
|---|---|
| VIU/VENC/VCBUS 位为 **0**（assert 中） | 说明固件把 VPU 按在复位里 → deassert 后即可读，S4 可继续 |
| 位为 **1**（已 deassert）**且 VPU 仍 panic** | 复位与电源都不是原因 → 只剩 ATF 的 VPU 安全门或基址/映射问题；此时**不再盲试**，改用只读探针把 `0xff900000` 与相邻窗口（`0xff800000`/`0xffa00000`）一起试读，定位是哪一段不可访问 |
| 打印 `vpu rst:` 后立刻 panic（无 `vpu read`） | 同上（复位已记录，故障在 VPU 窗口本身） |

---

## 四、还可省掉的两次开机（如果你同意）

1. **不再单独测 PHY/HPD**：`meson_dw_hdmi_init()` 与 PHY 值已经完整（§2.4），可直接并入 S4 构建。
2. **不再单独测 VENC**：1080p60 的 18 个字段已抄录，VENC 写入可以一次成型；出问题时靠 panic pc 或 `vpu read` 回读定位。

---

## 五、结论

- **能少测**：refs 已经把时钟、PLL、PHY、VENC、OSD、DW-HDMI 的全部寄存器值给全，剩余未知只有"复位状态"一项，b122b 一次开机即可拿到；
- 之后的 S4/S5 可以**一次构建**做完（约 800–1200 行），而不是再拆成 3–4 次探针；
- 唯一需要保留的"逐步"是：先让显示器**出信号**（VENC/DPI/HDMI 就绪），再让 VPU **扫描帧缓冲**——这两步合并在同一次构建里，用回读判断哪一步没成。

---

## 六、b122b 的教训（必须记住）

按 G12A 的复位编号去写复位控制器（`0xffd01004`，assert VIU=5/VENC=10/VCBUS=13/BT656=37/VENCI=134/VENCP=135）后，
**SD 卡读取在随后的 MMC 传输中挂死**（日志停在 `cmd17 … poll exit spin=6277`），系统半死。

结论：

1. **不要用猜的复位 ID 写复位控制器**；SM1 的编号与 G12A 不同，且其中可能落在存储/关键模块上；
2. 复位状态可以**读**（只读安全），但"解复位"要等拿到 SM1 的 `amlogic,meson-sm1-reset.h` 之后再动；
3. 之后所有实验都遵守：**只写时钟门（安全）与电源域位（可逆），不写复位控制器**。

## 七、还没排除的最后一条（b123 正在测）

Linux 的 VPU 电源域开**两个**时钟，其中 `CLKID_VPU_INTR` 定义在 **`HHI_GCLK_MPEG2` bit 25**（`g12a.c`：
`G12A_PCLK(g12a_vpu_intr, HHI_GCLK_MPEG2, 25, …)`）。这个门我们从未检查过——若它是关的，VPU 可以
"上电但拒绝一切寄存器访问"，正好解释 b116/b121 的现象。

`GCLK_MPEG` 组在 HHI `0x140` 起（MPEG0=0x140/MPEG1=0x144/MPEG2=0x148/OTHER=0x14c…），但离线资料没有确切
偏移，所以 b123（`vpu-clk=1`）先**整组打印**，再**只置 bit25**（时钟门，非复位），最后读 VPU。

---

## 八、厂商固件（你提供的两份备份）给出的新事实

从 `slimbox\x96-backup-full` 与 `01\01-分区镜像` 提取到：

| 文件 | 内容 |
|---|---|
| `env.img` | 原厂 U-Boot 环境：`fb_addr=0x3d800000`、`fb_width=1920/fb_height=1080`、`outputmode=2160p60hz`、`logo=osd0,loaded,0x3d800000`、`hdmitx=0x2f,422,12bit` |
| `mmcblk0boot0.bin` | 完整 BL2/BL30/**BL31**/BL32/BL33 链（`BL31 ARB check`、`BL3x CHK`） |
| `boot.img` | uImage：`Linux-4.9.113`、ARM32、load `0x00108000`、comp=none；内含 ARM zImage（魔数 `0x016f2818`） |
| `boot.img` 的 second | gzip → `AML_` 容器，内含 **4 份未压缩 DTB**（`vendor-dtb-0..3.dtb`，g12a 系） |

### 8.1 厂商 DTS 给出的确定信息

```
io_vcbus_base { reg = <0xff900000 0x40000>; }     ← VPU/VCBUS 地址与 mainline 一致
vpu { compatible = "amlogic, vpu-g12a"; clock-names = "vapb_clk","vpu_intr_gate","vpu_clk0","vpu_clk1","vpu_clk";
      clk_level = <0x07>; }                        ← 无 reg，驱动硬编码地址
amhdmitx { clock-names = "venci_top_gate","venci_0_gate","venci_1_gate","hdmi_vapb_clk","hdmi_vpu_clk";
           ic_type = <0x0a>; }
```

### 8.2 `HHI_VPU_CLK_CNTL` 的完整位域（`g12a.c`）

| 字段 | 位 |
|---|---|
| `vpu_0` | div `[6:0]`、mux `[11:9]`、gate `bit8` |
| `vpu_1` | div `[22:16]`、mux `[27:25]`、gate `bit24` |
| `vpu`（最终选择） | **`bit31`**：0 = 用 vpu_0，1 = 用 vpu_1 |

b119 实测 `0x100` → **bit31=0，VPU 走 vpu_0，门开**。所以 b125 去开 `vpu_1`（bit24）是在动一棵
**没有被选中**的时钟树，改动后 SoC 直接挂死——这也是"不要盲写时钟寄存器"的第二个实例。

### 8.3 厂商内核**无法静态反汇编**（实测结论）

| 检查 | 结果 |
|---|---|
| 唯一 gzip 流（`0x6f7c`）解压 | 8,912,268 B，但 `Linux version`/`amhdmitx`/`vpu` **命中 0**，零字节占 21% |
| `0x984` 处的 "FDT" | size 字段 = 82,580,480（超出文件）→ 巧合魔数，不是真 DTB |
| 结论 | 内核载荷被**加密/混淆**（Amlogic 厂商 secure kernel），静态拿不到有效代码 |

因此复位 ID 无法从内核里恢复。唯一**从未测量**的是复位控制器状态（读安全、写危险），b126
（`rst-dump=1`）会读 `0xffd01004` 五个字并打印，最后才读 VPU。


