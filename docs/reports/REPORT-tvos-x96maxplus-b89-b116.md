# tvOS 17.6.1 (21M80) on X96max+ / S905X3 — 阶段性技术报告（b89 → b116）

日期：2026-12-05
范围：从 AMFI 墙之后（b89）到显示探针（b116）的全部因果、公式、卡片资产与遗留问题
配套文档：`HANDOFF-b99.md`（b98 里程碑）、`HANDOFF-b39.md`（更早阶段）

---

## 1. 结论摘要

**已达到**：板子能完整走完 U-Boot → DarwinBoot → XNU → APFS 根卷 + Data 卷 → 全部 launchd 早期
boot task（54 个）→ `Early boot complete. Continuing system boot.` → 用户态进程运行，**0 panic、
0 用户态崩溃**（b106/b112 基线）。

**未完成**（两条独立线）：

| 线 | 现状 | 卡点性质 |
|---|---|---|
| 显示（B） | HDMI 全黑，`DARWINBOOT: video base=0x0` | 缺帧缓冲：无 GOP，需要 XNU 侧 SM1 显示驱动 |
| Data 持久化（A） | 存储代码已就绪，默认关闭 | SD 写命令成功后卡静默，控制器收尾未解决 |

---

## 2. 关键公式与常量

### 2.1 载荷上限

`uxboot.img` 被重定位到 `0x1080000`，secmon 占 `0x5000000`：

```
上限 = 0x5000000 - 0x1080000 = 0x3F80000 = 66,584,576 B (63.5 MiB)
当前 = 57,006,080 B（余量 9.6 MiB）
```

超出上限时 `bootm` 静默失败并回落到 eMMC 的 Android。

### 2.2 payload 卷

FAT16（`[payload] fat32 = false`）。FAT32 会被 DarwinBoot 误算尺寸 → `Bad Buffer Size`。

### 2.3 卡与窗口布局（实测，本卡 29.13 GB）

| 区域 | 字节偏移 | LBA | 大小 |
|---|---|---|---|
| 分区 1（payload/FAT，E:） | 1,048,576 | 2,048 | 120 MiB |
| 分区 2（userdata 镜像，F:） | 126,877,696 | 247,808 | 9,382,658,048 B |
| ├ SHNGROOT manifest | 126,877,696 | 247,808 | 1 MiB |
| ├ **OS 窗口** | 127,926,272 | **249,856** | 6,757,023,744 B |
| └ **SystemOS 窗口** | 6,884,950,016 | **13,447,168** | 至分区结束 |
| 分区 2 结束 | 9,509,535,744 | 18,573,312 | — |
| 卡容量 | — | **61,081,600** 扇区 | 29.13 GB |

窗口地址由 `unixnu build userdata` 的规则决定：`1 MiB manifest → 各窗口按 1 MiB 对齐顺序排列`。

### 2.4 Data 种子（packed）

magic `DBRDISK1`，u64 逻辑大小 @16，u32 段数 @24，`(offset, length)` 记录 @32。本卡种子：
1,147,072 B 文件、逻辑 2 GiB、UUID `64C39613-5089-4773-814D-D29709CA3200`。

### 2.5 持久层布局（`PersistOverlay.h`）

```
kBlock = 4096
bitmapBlocks(pages) = ceil(pages / (8 * 4096))
windowBlocks(pages) = 1 (header "SHNGDATA") + bitmapBlocks + pages
2 GiB 种子: pages = 524,288 → bitmap = 17 → window = 524,306 块 ≈ 2.15 GB
```

### 2.6 SD_EMMC 控制器要点（U-Boot `meson_gx_mmc.h`）

| 位 | 含义 | 我们的教训 |
|---|---|---|
| `CMD_CFG_DATA_IO` BIT(18) | 数据传输 | — |
| **`CMD_CFG_DATA_WR` BIT(19)** | **写方向** | 缺它 → 写命令根本不启动（b109） |
| `CMD_CFG_BLOCK_MODE` BIT(9)、`CMD_CFG_LENGTH` bits 8:0 | 块模式与块数 | n=1 时用 LENGTH=0（与读相同） |
| `CFG` bits 11:8 | 响应超时 | 未编程 → 编程中的卡被判超时（b114） |
| `STATUS` bit13/11 | `END_OF_CHAIN` / `RESP_TIMEOUT` | 判读失败原因的依据 |

---

## 3. 因果链 b89 → b116

每轮只改一件事；内核列给出 canary sha256 前 16 位。

| 轮次 | 内核 | 改动 | 结果 |
|---|---|---|---|
| b89 | `470de0fa` | ADT 增加 `/filesystems/DoNotUseSEP` | APFS 首次 attach（8 个 `dev_init`）、根卷匹配、Data 可写；`mount-phase-1` 退 66 → panic |
| b90 | `d4bdad7a` | `IOKitBSDInit` 复用 ADT 的 `/filesystems` | 未 attach（见 §4）；该构建同时误删了 SEP kext |
| b91 | `daaf0674` | 恢复 SEP + 注册替身 | `AppleKeyStore is a duplicate` panic |
| b92 | `6261cb57` | = b79 + fstab 复用（SEP 在、无替身） | 根+Data+三个 mount task 全过，停在 `keybag -8` |
| b94 | `b8e182dc` | 替身在 MMC start 注册（父节点用 `getPlatform()`） | `attachToParent+0x54` 数据异常，`far=0x8` |
| b95 | `176512e2` | 父节点改用 `start()` 的 `provider` | 同地址再崩 → 不是父节点问题 |
| b96 | `5c9102c7` | 新分配服务补 `init()` | 替身注册成功且早于 publish；仍未 attach（竞态输） |
| b97 | `a60af5c3` | 移除整个 SEP 家族 | 未单独验证 |
| **b98** | **`e13e5595`** | **发布根窗口前 `IOSleep(1500)`** | **APFS attach、根卷、Data、全部 boot task、用户态**（首次到 `Early boot complete`） |
| b101 | `215acbde` | 关闭逐笔 I/O 日志 + 锁态改 3 | 失败：`apfs_sysctl_register` 缺失 |
| b102 | `37ffaf24` | 改为等 `AppleAPFSContainer` + 8 s | 失败（容器 `absent`） |
| b103 | `3720373b` | 种子读节流 600×1 ms | 失败 |
| b104 | `a61b3182` | 仅降噪（b98 功能配置） | 失败 → 证明日志量本身是变量 |
| b105 | `e13e5595` | 全部回滚重建 | **与 b98 逐字节相同**（可复现性证据） |
| b98b | `e13e5595` | 同镜像第二次开机 | **再次成功**、0 崩溃 |
| **b106** | **`570baebb`** | 发布前保留逐笔日志、发布后由 MMC 关闭 | **成功**；日志 173 KB → 81 KB，`NRB-DIAG` 只剩 84 行 |
| b108 | `4e478c23` | Data 持久层 + SD 写路径（CMD24/25） | 存储窗口接受，但 `header 1` → 保持易失 |
| b109 | `4e478c23` | 加 `data-reset=1`（Install） | 写失败：`status=0xd9ff0000`（命令未启动） |
| b111 | `a3cb587e` | 加 `CMD_CFG_DATA_WR` + CMD13 诊断 | 写启动，卡随后静默；84 个进程崩溃 |
| b112 | `de55af0b` | 存储改为 `data-store=1` 才启用 | **稳定基线**：完整启动、0 崩溃 |
| b113 | `21f96de7` | 存储移到 LBA 19,000,000 + ACMD23 + ready 轮询 + 自检 | 写后卡静默，自检 `write=0` |
| b114 | `7af6ec0a` | 响应超时拉满 + 忙等容忍静默 | `write=1`（写成功！）但 `answers=0 silent=400`：等待只有微秒级 |
| b115 | `bd62f411` | 忙等改为 `IOSleep(10)`×80 | 写后卡对读也静默，**启动未完成** |
| b116 | `3868cecd` | 显示寄存器探针（`display-probe=1`） | 待验证 |

---

## 4. 时序竞态：APFS attach 的真正条件（10 次开机 1:1）

| 日志 | `apfs_sysctl_register`（APFS 初始化完成标记） | `dev_init:` 行数 | 结果 |
|---|---|---|---|
| b69 / b79 / b89 / b92 / b98 / b98b | 有，且早于 `published window` | 8 | attach，继续启动 |
| b73 / b84 / b88 / b90 / b90b / b96 | **无** | 2（仅种子） | 卡在 `Waiting on … UUID` |

机制：`AppleAPFS` 的 media nub 只在模块初始化完成后匹配新发布的 `IOMedia`；我们的窗口在 MMC 驱动
`start()` 里发布，若早于初始化完成就永远匹配不上，且会把 APFS 初始化**卡死**（b102 中 180 s 后
`sysctl` 仍未出现）。b98 之所以成功，是因为逐笔 I/O 日志把早期启动拖慢了几百毫秒。

**教训**：b84/b90/b96 的"移除 SEP kext"与失败相关，但真因是时序——相关性不是因果。

---

## 5. 离线反汇编结果（tvOS kernelcache）

kext 代码在 `__PLK_TEXT_EXEC`（VA `0xfffffff0068be000`，文件偏移 `0x1fbe000`，大小 `0x11c5c8`）。

### 5.1 `/filesystems/fstab` 的完整 schema

| 代码地址 | 读取对象 |
|---|---|
| `0x695e5a0` | 路径 `/filesystems/fstab` |
| `0x695e5cc` | `os_env_type`（4 B） |
| `0x695e5e0` | `max_fs_entries`（4 B） |
| `0x695e894` / `8bc` / `8e4` / `924` / `93c` / `9fc` | 每项 `vol.fs_file` / `vol.fs_type` / `vol.fs_mntopts`（`,` 分隔） / `vol.fs_passno` / `vol.fs_ephemeral`（配合 `ramdisk`） / `vol.fs_role` |
| `0x695ea38` | `BSD Name` + `/dev/` 拼设备路径 |

`0x695e5f8` 属性读取失败即走 `0x695e610` 的报错
（`DT_get_fstab_entries:12205: failed to get filesystem entry at: %s`）。这解释了 b89 的 66（ADT 有
`/filesystems` 无 `fstab` 子节点）与 b92 的通过（复用 ADT 节点并补两个属性）。

### 5.2 `dev_init` 的身份

入口 `0x68ceacc`，只打日志（读 `internal`/`solidstate`/`external`、块大小块数、
`dev-pending-write-wait`），三个调用者：

| 调用者 | 身份 |
|---|---|
| `0x68ee0e4` | sparse backend 容器加载（`image-type`/`sparse`/`container_load_with_callback`） |
| `0x693e254` | `apfs_vfsop_mount`（含 `handle_crypto_mount`） |
| `0x69a9d98` | **`nx_dev_init`**（容器级设备初始化；失败分支 `nx_dev_init:717`，其前是 `nx_checkpoint_load_data`/`obj_checkpoint_get`） |

---

## 6. SD 写路径：四条已确认事实与未解点

| # | 事实 | 证据 |
|---|---|---|
| 1 | 写方向位必须显式置：`CMD_CFG_DATA_WR = BIT(19)` | b109 `status=0xd9ff0000`（低 16 位为 0，命令未启动）→ b111 命令启动 |
| 2 | 多块写前需 ACMD23（经 CMD55 告知块数） | Linux/U-Boot 标准流程，已加入 |
| 3 | 写后必须等卡编程完成，且等待要**毫秒级** | b114 `write=1` 但 `answers=0 silent=400`：`spinPause` 只有微秒 |
| 4 | 控制器响应超时字段（`CFG` bits 11:8）必须编程 | b114 后改；之前编程中的卡一律被判超时 |

**未解点**：写命令成功后卡对后续命令（含**读**）静默，b115 中导致启动未完成。需要控制器侧收尾
（DAT 忙释放、链复位）或 DAT 线时序核查；这需要逻辑分析仪级手段，不再用开机次数盲试。

**布局教训**：第一版存储基址 `0x00D00000`（LBA 13,631,488）落在 **SystemOS 窗口内**（该窗口自
13,447,168 起）。已改为 **LBA 19,000,000**（分区之后首个空闲区，2.03 GiB，结束在 23,259,840）。

---

## 7. 显示：机制与地址（b116 起）

`NativeGOPPresenter` 只从 `PE_current_console()` 取帧缓冲，而该值来自 **boot args 的 `Video` 字段**
（`pexpert/arm/pe_init.c:428`），由 DarwinBoot 的 `DarwinBootVideoFromGop` 从 **EFI GOP** 填充。我们
没有 GOP（`video base=0x0`），所以链路要补两段：

```
GOP(缺) → DarwinBoot Video[6] → boot args → PE_state.video → NativeGOPPresenter → NativeLegacyDisplay → WindowServer
```

SM1 显示寄存器（Linux `meson-g12-common.dtsi`，SM1 与 G12A 同族）：

| 模块 | 基址 | 用途 |
|---|---|---|
| VPU | `0xff900000`（1 MiB） | VIU/OSD 扫描输出、canvas |
| HHI | `0xff63c000`（4 KiB） | VPU/HDMI/VAPB 时钟门与复位 |
| HDMI TX | `0xff600000`（64 KiB） | `amlogic,meson-g12a-dw-hdmi`：DW-HDMI 核、PHY、DDC |
| 电源域 | `0xff800000`（ao sysctrl） | `pwrc`（VPU/HDMI 供电） |

**关键旁证**：alioth 与 sirius 的设备记录显示，锁屏/桌面是用 **CPU blit** 合成的
（`gpu offered=0 done=0`、`SWAP calls=7 ok=7`、`NativeLegacyDisplay` 校验并缩放 surface
1332/1332 通过），因此显示不需要 GPU 驱动，只需要"一块帧缓冲"。

### 7.1 探针实测（b116 / b117）

| 轮次 | 动作 | 结果 |
|---|---|---|
| b116（`3868cecd`） | 一次性读 VPU/HHI/HDMI 各 8 个寄存器 | **读 `0xff900000` 即挂总线**：日志停在 `display vpu 0xff900000:`，启动未完成 |
| b117（`1cca3d64`） | 分级探针，只读常开块 | 成功，系统完整启动、0 崩溃 |

b117 实测值：

```
display hhi  0xff63c000: 00000000 00000000 00000000 000000ff f800000f 00000000 00000000 00000000
display pwrc 0xff800000: 00000000 00000000 00000000 0000000d 00004200 00000011 00330000 00000000
```

结论：HHI/AOBUS 可访问且有非零门控值；**VPU 未上电，访问即 stall**，因此任何 VPU 访问之前必须先做
"电源域 → 时钟门 → 复位"三步（Linux 对应 `pwrc` 与 `clkc` 的 `CLKID_VPU`/`VAPB`/`HDMI`）。


---

## 8. 卡片与资产清单（保留）

| 资产 | 大小 | sha256（前 16） | 用途 |
|---|---|---|---|
| `card-b112-head.img` | 134,217,728 | `70e0d7c8506f7afc` | **稳定基线**（能完整启动、0 崩溃） |
| `card-b116-head.img` | 134,217,728 | `0134fc99aa59610b` | 显示探针（`display-probe=1`），待验证 |
| `card-b71-head.img` | 134,217,728 | `6c7ba60817034e0a` | 组卡基底（splice 的输入） |
| `kernel112.macho` | 52,314,112 | `de55af0b4d69517d` | 基线内核（存储默认关） |
| `kernel116.macho` | 52,314,112 | `3868cecd19667a35` | 显示探针内核 |
| `adt-generated-b89.bin` | 13,048 | `278a761a11f3257a` | 生成版 ADT（`DoNotUseSEP` + `phandle`） |
| `adt-b109.bin` | 13,048 | `187287a8abc3bd18` | 同上（b109 构建产物） |
| `seed-old-b69.dbr` | 1,147,072 | `8b88ad3717253a72` | packed Data 种子（逻辑 2 GiB） |

**摘要校验**：`card-b112-head.img` FULL `70e0d7c8506f7afc180055d2261637157d6cb4c057c9b58f0328702263d0a342`
PREFIX `8559e0b58ce833aaec28a19bd09d0388befb95cbbeb343247307b321730ba0e9`；
`card-b116-head.img` FULL `0134fc99aa59610b011cea90533d36deb54e26380b77c617b012d1d4ee29fc20`
PREFIX `89cb728eddb59dbee283655f490746f554aeab69903e5da9285e007c79d2635c`。

**清理**：已删除 47 张被取代的卡镜像（`card-L1a*/L1b*/b60…b115`、`b11-readback-head.img`）与 86 个
被取代的内核，目录 35 GB → 25 GB。保留 105 份串口日志（`probeL1b*.log`）作为证据。

---

## 9. 复现步骤

```bash
# 内核（当前树 = 显示探针 + 存储按需开启）
cd /root/unixnu-build/UniXNU
XNU_OWNER_DATA_VOLUME_UUID=64C39613-5089-4773-814D-D29709CA3200 \
UNIXNU_IPSW=/mnt/d/caogao/AppleTV5,3_17.6.1_21M80_Restore.ipsw \
./unixnu build kernel -D ../UniXNU-x96maxplus \
  --kernelcache /mnt/d/caogao/wp9/tvos17.6.1-j105a-kernelcache.macho --ipsw $UNIXNU_IPSW

# 组卡（ARGS_EXTRA 用于一次性附加启动参数）
cd /mnt/d/caogao/wp9
ARGS_EXTRA=" display-probe=1" ADT=adt-b109.bin SEED=seed-old-b69.dbr KERNEL=kernel116.macho \
  SIZE_MIB=54 python3 make-handmade-payload.py /tmp/payload.img
python3 splice-payload.py card-b71-head.img /tmp/payload.img card-b116-head.img
python3 preflight.py card-b116-head.img --expect-kernel 3868cecd --handmade-payload

# 写卡：Start-Process pwsh -Verb RunAs -File b116-write.ps1（读回 PREFIX 必须 match）
# 抓串口：serial-passive.ps1 -PortName COM5 -LogPath probeL1bXXX.log
```

`preflight.py` 共 **33 项**，其中 3 项针对历史事故：替身与 `AppleSEPKeyStore` 互斥（b91）、
分配后必须 `init()` 再 `attach()`（b94/b95）、弱声明必须在文件作用域（b93/b94）。

---

## 10. 教训

1. **一次只改一件事**；构建副产物（如删 kext）会被误当成变量。
2. **符号检查不够**：`grep` 通过 ≠ 运行时能 attach；要补源码级静态断言。
3. **相关性不是因果**：判定方法是找"成败 1:1 对齐的日志标记"（§4）。
4. **崩溃地址要查符号**：`pc …8f9004` → `IORegistryEntry::attachToParent+0x54` 才定位到缺 `init()`。
5. **等待单位要核对**：`spinPause` 是微秒，SD 写 flash 是毫秒（b114）。
6. **改板级 `board.toml` 后要重建 payload**：回滚脚本曾把 `[adt.filesystems.bytes]` 一起冲掉。
7. **平台差异要查官方文档**：`CMD_CFG_DATA_WR`、ACMD23、Data 区分配规则都写着，猜不出来。

---

## 11. 下一步（按优先级）

1. **验证 b116 显示探针**：读 VPU/HHI/HDMI-TX 寄存器与 HPD，判断是"从零初始化"还是"固件已初始化"。
2. **DarwinBoot ADT 回退**（半天）：GOP 缺失时用 ADT 的 `video-base/rowBytes/width/height/depth`
   填 `Video[6]`，让 XNU 拿到帧缓冲描述。
3. **SM1 显示驱动**（天级起）：照 U-Boot `meson_dw_hdmi.c` 移植时钟/电源/复位与 DW-HDMI 初始化，
   VPU OSD 扫描输出；配合 `NativeGOPPresenter`/`NativeLegacyDisplay` 出画面。
4. **持久化**（需仪器）：核查写后 DAT 忙释放与控制器收尾；或整体移植 U-Boot 写例程作对照。
