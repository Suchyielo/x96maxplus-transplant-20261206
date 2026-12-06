# twilight-xnu USB 镜像拆解分析（`C:\caogao1\twilight-usb.img`）

分析日期：2026-12-06
镜像：8,589,934,592 B（8 GiB），MD5 未知，sha256 见 §1
工具：`fdisk`、`mtools`（mcopy/mdir）、Python（结构解析）、`strings`
产出目录：`C:\caogao1\analysis\p1\`（payload 与容器内所有条目已导出）

---

## 1. 分区布局（MBR，非 GPT）

```
Disk twilight-usb.img: 8 GiB, 16777216 sectors
Disklabel type: dos, identifier 0x54574c31  ("TWL1")

#  Device   Boot  Start     End       Sectors   Size  Type
1 twilight-usb.img1  *   8192    532479     524288   256M  e  W95 FAT16 (LBA)
2 twilight-usb.img2      532480  8398847    7866368   3.8G  af  (实测 APFS 容器: NXSB@0x20)
3 twilight-usb.img3      8398848 16777215   8378368   4.0G  af  (实测 HFS+ 卷: 'HX' @1024)
```

**第一个结论**（也是我们最该学的）：
**根卷是 APFS（第 2 分区），`/private/var` 是 HFS+（第 3 分区）**——
他们完全绕开了"APFS Data 卷 + 持久覆盖层"这条路，所以不需要 `native_ufs_store_*`。
对应启动参数 `root_apfs=usb_darwin var_hfs=usb_darwin_data`。

---

## 2. 启动链（U-Boot，只改一个环境变量）

分区 1（FAT16，卷标 `TWILIGHT`）只有三个文件：

| 文件 | 大小 | 作用 |
|---|---|---|
| `aml_autoscript` | 371 B | Amlogic autoscript，**唯一改动 eMMC 的地方** |
| `cfgload` | 366 B | 二级脚本，负责加载 `twl.img` |
| `twl.img` | 43,091,968 B | Android boot image，真正载荷 |

### `aml_autoscript`（全文）

```sh
setenv cfgloadusb 'if fatload usb 0:1 ${loadaddr} cfgload; then setenv device usb; setenv devnr 0; setenv partnr 1; autoscr ${loadaddr}; fi'
setenv bootfromusb 'usb start; if usb storage; then run cfgloadusb; fi'
setenv bootcmd 'run bootfromusb; run storeboot'
saveenv
run storeargs
run bootfromusb
```

要点：`bootcmd` = 先试 USB，失败再 `storeboot`（原生 Android）。
**eMMC 唯一被写的东西就是这一个 `bootcmd` 变量**（与其 FAQ 一致）；拔盘即回 Android。

### `cfgload`（全文）

```sh
echo "tvOS from ${device} ${devnr}:${partnr}"
if fdt addr ${dtb_mem_addr}; then echo "dtb in place"; else run common_dtb_load; fi
setenv twl_addr 0x08000000
if fatload ${device} ${devnr}:${partnr} ${twl_addr} twl.img; then bootm ${twl_addr}; bootm start; bootm loados; bootm prep; bootm go; fi
```

要点：**加载地址 `0x08000000`（128 MiB）**，比我们的 `0x1080000`（16.5 MiB）高得多，因此载荷上限
不受 secmon 挤压；`bootm` → start/loados/prep/go 四步走（Amlogic bootm 的状态机）。

---

## 3. `twl.img`（Android boot image）

| 字段 | 值 |
|---|---|
| magic | `ANDROID!`，page size **2048** |
| name | `twloader` |
| kernel | 38,504 B @ `0x02000000`（ARM64 引导桩，`twloader-kernel.bin`） |
| ramdisk | **43,000,032 B** @ `0x01000000`（即 `XNUPX` 容器，已拆） |
| second / tags | 无 / `0x100` |
| cmdline 字段 | 空（命令行在容器里，见 §5） |

---

## 4. `XNUPX` 容器格式（`twloader-ramdisk.img`）

```
偏移 0   : "XNUPX"
偏移 4   : u32  总长度（0x0290E060 = 43,049,056）
偏移 8   : 条目序列，每项 = 16 字节名字（NUL 填充） + u64 长度 + 数据，下一项按 16 字节对齐
```

四个条目（全部已导出到 `analysis/p1/xnupx/`）：

| 条目 | 大小 | 起始偏移 | 内容 |
|---|---|---|---|
| `kernel` | 16,240,264 B | `0x20` | Mach-O 64 内核（`cffaedfe`） |
| `ramdisk` | 4 MiB | `0xF7CEC8` | 32 B 头 + **APFS 容器**（`NXSB`，块 4096、1024 块），内含 `/redwood/sbin/init`、`/dev/md1` |
| `ramdisk1` | 22,614,016 B | `0x137CEE0` | 32 B 头 + **APFS 容器**，根卷注入层（见 §7） |
| `cmdline` | 322 B | `0x290DEF8` | 内核命令行（见 §5） |

内核 Mach-O 头：`cputype=0x0100000c`(arm64)、`ncmds=25`、`sizeofcmds=0x1320`、首段 `__TEXT`。

---

## 5. 内核命令行（完整原文，是他们整套移植的"功能清单"）

```
cpus=4 usbdisk=1 root_apfs=usb_darwin var_hfs=usb_darwin_data loader_return_after=0
epoch=1794350693 twl_hang=90 fbwidth=1920 fbheight=1080 cec=1 w2=6 w2bt=3 twl_monitor=0
hdmitx=1 mali=8 metal=1 gles=1 mali-pool=192 fb_flip=1 hdmiaudio=3 amlcpu=1 mali-clients=*
twl_restart=1 optee=2 optee_delay=10 vdec=7 vdec_delay=25
```

| 参数 | 含义 | 我们是否有对应能力 |
|---|---|---|
| `cpus=4` | 4 核 | ✅ |
| `usbdisk=1` | 存储后端 = USB | ⚠️ 我们是 SD |
| `root_apfs=usb_darwin` | 根卷 APFS 卷名提示 | ✅ 我们按 UUID |
| **`var_hfs=usb_darwin_data`** | **/private/var 走 HFS+** | ❌ 我们没有 HFS+ 路径 |
| `loader_return_after=0` | 引导器返回策略 | — |
| `epoch=…` `twl_hang=90` | 时间基准 / 挂死阈值 90 s | 部分 |
| **`fbwidth=1920 fbheight=1080`** | **帧缓冲几何走启动参数** | ❌ 我们 `Video` 全 0 |
| `cec=1` | HDMI-CEC（遥控） | ❌ |
| `w2=6 w2bt=3` | WiFi / 蓝牙 | ❌ |
| `hdmitx=1` | HDMI TX 驱动启用 | ❌ |
| `mali=8 metal=1 gles=1 mali-pool=192 mali-clients=*` | Mali GPU + Metal + GLES | ❌ |
| `fb_flip=1` | 帧翻转模式 | ❌ |
| `hdmiaudio=3` | HDMI 音频 | ❌ |
| `amlcpu=1` | Amlogic CPU 频率/电源 | ❌ |
| `twl_restart=1 twl_monitor=0` | 重启/监控策略 | — |
| `optee=2 optee_delay=10` | OP-TEE | ❌ |
| `vdec=7 vdec_delay=25` | **硬件视频解码** | ❌ |

---

## 6. 内核事实与显示栈（从 `xnupx/kernel` 提取）

- **版本**：`Darwin Kernel Version 22.5.0`、`xnu-8796.121.2`（macOS 13 / iOS 16 世代，不是 tvOS 17 内核）
- 源码路径痕迹：`/home/davi/clones/twilight-xnu/hakios/xnu-src/xnu-8796.121.2/bsd/hfs/...`
  → **HFS+ 文件系统确实编进内核**（这也是他们能用 HFS+ 做 /private/var 的前提）

显示/图形栈（我们最需要的参考）：

| 组件 | 证据 | 作用 |
|---|---|---|
| `MiniIOMobileFramebuffer` | 大量日志串：`display %ux%u on a panel of %ux%u (%u bytes per row)`、`%u modes of the TV published (TimingElements)`、`fb_flip`、`GPU hand-off: %llu frames by the GPU, %llu by the processor` | **自研 IOMobileFramebuffer**（不是 GOP presenter），支持 GPU/CPU 双路径与模式列表 |
| `hakios_hdmitx_*` | `__ZL12colorElementPK19hakios_hdmitx_color`、sysctl `kern.hakios_hdmitx_{cmd,dump,bootdump,matchrate}` | Amlogic HDMI TX 驱动，**带 sysctl 调试面** |
| HDMI 寄存器调试串 | `HDMI TX registers: "c OFF [VAL]" COR byte, "t"/"k"/"a"/"p" OFF [VAL] TOP/CLKCTRL/ANACTRL/PWRCTRL word, "v" VCBUS 0x1a00-0x3fff` | 说明他们对 **TOP/CLKCTRL/ANACTRL/PWRCTRL + VCBUS** 四组寄存器做了可读写映射 |
| HDMI 命令面 | `HDMI: 1 state, 2 EDID, 3 set the mode, 4 output off, 5 CEC standby, 6 CEC one touch play, 7 SCDC, 8/9 OSD blend YCbCr/RGB` | 一个命令接口即可 set mode/EDID/CEC/SCDC |
| `NativeMaliMetal` | `(Mali-G310)`、`(NOT the expected Mali-G310, arch 10.12 product 4)`、`metal=1: the accelerator names NativeMaliMetal (the Mali-G310's, over PanVK)` | Mali-G310 Metal 走 **PanVK** |
| `AppleARMBacklight` | 串存在 | 背光（内屏设备） |

---

## 7. 两个 ramdisk 的内容（注入层）

`ramdisk`（4 MiB）：`/redwood/sbin/init`、`/dev/md1`、`/dev/console`
→ 一个**极小的引导用 APFS 卷**（root 路径前缀 `/redwood`）。

`ramdisk1`（22.6 MB）：根卷注入层，可见内容：

```
lib/TwlAudio.driver                 ← 自研音频驱动
LaunchDaemons/…com.apple.terminal 相关 … 若干 plist（terminusd / mediaremoted /
                                    mobileactivationd / afcd / bluetoothuserd /
                                    cfprefsd / IOAccelMemoryInfoCollector）
aliMetal.bundle                     ← Metal 注入 bundle（80 KB）
inject.conf                         ← 注入清单（300 B）
```

说明他们是**在系统卷之外用注入层打补丁**（驱动 + LaunchDaemon + Metal bundle），
而不是像我们那样把驱动全部预链接进内核。

---

## 8. 与我们的方案对照

| 维度 | twilight | 我们（X96max+/S905X3） | 可借鉴度 |
|---|---|---|---|
| 引导 | U-Boot 脚本 + `bootm 0x08000000` | U-Boot + `uxboot.img @0x1080000` | 中：可把加载地址抬高以获得更大载荷（需确认 SM1 内存图） |
| eMMC 改动 | 仅 `bootcmd` 环境变量 | 完全不改（连变量都不改） | 我们更保守 |
| 载荷容器 | `XNUPX`（16B 名 + u64 长） | FAT16 payload（DarwinBoot + kernel + ADT + seed） | 低：两套体系 |
| 根卷 | APFS @ 分区 2 | APFS @ 窗口（LBA 249,856） | 同 |
| **/private/var** | **HFS+ @ 分区 3** | APFS Data + 内存种子（未持久化） | **高：换掉整套 store 难题** |
| 显示 | 自研 IOMobileFramebuffer + hdmitx + Mali Metal | 无 | **高：fbwidth/fbheight + 自己的 IOMobileFramebuffer** |
| 输入 | HDMI-CEC | 无 | 高（CEC 比 USB HID 简单） |
| 视频 | 硬件 vdec（`vdec=7`） | 无 | 低（工作量大） |
| 组件组织 | 注入层（driver/plist/bundle） | 全部预链接进内核 | 中：注入层更易迭代 |

---

## 9. 对我们下一步的五条可执行结论

1. **framebuffer 几何走启动参数**（`fbwidth`/`fbheight`）是他们已验证的做法——我们不必等 GOP，
   只要在 ADT/boot args 里给出几何，再让 `NativeGOPPresenter`/自研 IOMobileFramebuffer 使用。
2. **HDMI TX 调试面必须做**：一个 `cmd`/`dump` sysctl 就能免去反复刷机；他们连寄存器分组
   （TOP/CLKCTRL/ANACTRL/PWRCTRL + VCBUS）都写进了帮助串。
3. **/private/var 用独立文件系统**（HFS+ 或独立 APFS 卷）比 APFS 持久覆盖层简单一个数量级——
   前提是我们内核里有该文件系统驱动（他们的内核确实编入了 `bsd/hfs`；我们 tvOS 内核可能没有）。
4. **加载地址可抬高**：他们用 `0x08000000`，载荷 43 MB 无压力；我们卡在 63.5 MiB 上限。
5. **注入层优于全预链接**：驱动/plist/bundle 放系统卷外的注入层，便于反复迭代而不动内核。

---

## 10. 产出文件清单

```
C:\caogao1\analysis\p1\
  aml_autoscript        371 B      U-Boot autoscript（全文见 §2）
  cfgload               366 B      二级加载脚本
  twl.img               43 MB      Android boot image
  twloader-kernel.bin   38,504 B   引导桩（ARM64）
  twloader-ramdisk.img  43 MB      XNUPX 容器
  xnupx/
    kernel              16.2 MB    Mach-O 内核（Darwin 22.5.0 / xnu-8796.121.2）
    ramdisk             4 MiB      APFS 引导卷（/redwood/sbin/init）
    ramdisk1            22.6 MB    APFS 注入层（TwlAudio.driver / LaunchDaemons / aliMetal.bundle）
    cmdline             322 B      内核命令行（§5 全文）
```
