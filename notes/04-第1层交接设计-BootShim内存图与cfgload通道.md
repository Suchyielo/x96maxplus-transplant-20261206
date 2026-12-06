# 04 · 第 1 层交接设计：BootShim 内存图 + cfgload 主通道

- 日期：2026-11-29。状态：**纸面设计**，未上机；文中的探针均需老板逐项批准后由本地 agent 执行。
- 目的：把 PLAN.md 阶段 1/2 之间悬着的第 1 层（U-Boot bootm → BootShim → Mu-Silicium UEFI）交接落成可执行的内存图、打包参数与交付脚本，并列出定案所需的最小探针。
- 依据（本轮逐字阅读）：UniXNU 克隆 `docs/concepts/boot-chain.md`（全文）、`docs/porting/uefi-firmware.md`（全文）；本机 cfgload/cfgload2 脚本原件（`tvbox/work/LOS24BF/06-启动链CE_FLASH/`，64 字节脚本头之后正文）；E0016 冷启动日志 bootm 段与内核保留内存打印（日志行 330–420）；E0017 printenv（bootfromsd/cfgloadsd 等原文）；PLAN.md（全文）。
- 证据引用：E0011、E0014、E0016、E0017、E0018、E0019；结论引用：F0012、F0014、F0015、F0016。

## 1. 交接契约（UniXNU 侧的要求，逐条）

据 boot-chain.md §1 与 uefi-firmware.md 的 "Payload discovery"、"Device configuration"、"Boot image integration"：

1. **镜像形态**：Android boot 镜像；kernel 字段是一个 **gzip 流**，内容 = BootShim 在前、UEFI 固件卷（FD）在后；设备树**追加在 gzip 流之后**（`append_dtb = true` 时）。
2. **BootShim 按设备编译**：FD 基址与大小以 `-DFD_BASE/-DFD_SIZE` 编进 shim；`requires_kernel_header = true` 时 shim 自带 ARM64 Image 头，头里声明 shim+FD 的总跨度，引导器据此把整对装入并跳入。BootShim 的工作是把 FD **重定位到 FD_BASE** 并进入 UEFI，FDT 指针经 x0 透传。
3. **载荷（payload）通道**：FAT 载荷放在 boot 镜像的 **ramdisk 字段**；引导器把 ramdisk 放进 RAM，并把 `/chosen/linux,initrd-start` 与 `linux,initrd-end`（32 或 64 位大端）写进交给固件的 FDT。Mu-Silicium SEC 把入场 FDT 地址存入 HOB，`UniXNURamDiskDxe` 据 /chosen 把这段 RAM 发布为只读块设备，UEFI 再经 DiskIo+FAT 读到 `unixnu.toml` 与条目文件。**这是第 1 层最关键的一条契约**：没有 /chosen，UEFI 起来也找不到载荷。
4. **载荷范围约束**：initrd 范围须为完整 512 字节扇区的整数倍，且在 UEFI 使用期间保持保留（固件平台侧的内存图要配合，属固件移植内部事务）。
5. **设备配置模板**（uefi-firmware.md）：`[uefi_fd] base/size`、`[boot_image] header_version / base / kernel_offset / tags_offset / pagesize`、`kernel_compression = "gzip"`——这些都是**每设备可调的打包参数**，不是跨设备常量（其示例 FD_BASE=0xA7100000、pagesize=4096 均为示例设备的值）。

## 2. 本机内存图（全部为已证数据）

DRAM：U-Boot 报 3.8 GiB；BL2 训练确认 DDR3、可用 3928 MB（E0016）；内核识别 3,940,352K（E0016 日志行 419）。

### 2.1 固定占用与保留区

| 地址范围 | 内容 | 来源 |
| --- | --- | --- |
| 0x01000000（单点） | DTB 预载地址（`dtb_mem_addr`/`fdtaddr`）；cfgload2 把 DTB fatload 到这里 | E0014、E0017 |
| 0x01080000 起 | boot 镜像 fatload 地址（`loadaddr`），bootm 就地解压 kernel（LOS 例跨度 0x01080000–0x027cc020） | E0016、E0017 |
| 0x04000000（单点） | cfgload2 脚本 staging（stage1 fatload 到此并 autoscr） | cfgload 原件 |
| 0x05000000–0x05400000 | `linux,secmon` 保留 4 MiB（BL31/安全世界，不能碰） | E0016 内核打印 |
| 0x07400000–0x07500000 | ramoops 1 MiB | E0016 内核打印 |
| 0x1ffe5000–0x1ffff2dd | bootm 重定位后的最终 FDT（交给载荷的 x0）；上限 `fdt_high = 0x20000000` | E0016、E0017 |
| 0x3d800000（单点） | 帧缓冲/logo 地址（`fb_addr`；U-Boot preboot 的 init_display 会写这里） | E0017、E0016 |
| 0x7f800000–0x80000000 | `linux,meson-fb` 保留 8 MiB（LOS DTB） | E0016 内核打印 |
| 0xbd800000–0xd3c00000 | `linux,codec_mm_cma` 356 MiB（LOS DTB） | E0016 内核打印 |
| 0xd3c00000–0xd7400000 | 空档：bootm 的 ramdisk 落点（LOS 例 0xd3cb5000–0xd3e4b436）与 U-Boot 自重定位（reloc_addr = 0xd43d3690）都在这里 | E0016 |
| 0xd7400000–0xf0800000 | vm0/vdin0/vdin1 CMA、di_cma、ion-fb、ion-dev 等（LOS DTB） | E0016 内核打印 |
| 0xdf800000（上限值） | `initrd_high`：bootm 放 ramdisk 的天花板 | E0017 |

### 2.2 FD 落点决策

**FD_BASE = 0x40000000，FD_SIZE = 0x800000（8 MiB 预留；实际 FD 预计 3–6 MiB）。**

理由：0x40000000 位于大段空闲区（ramoops 结束 0x07500000 至 meson-fb 起点 0x7f800000 之间），避开上表全部已证占用——不在解压跨度内（我方解压跨度预计 0x1080000–约 0x1880000，FD 上限检查：shim+FD 解压后必须止于 0x1ffe5000 之前，即总长 < 约 248 MiB，毫无压力）、不压 logo 区、不碰 U-Boot 运行时（0xd43d…）与 ramdisk 落点区。2 MiB 对齐。固件 DTB 里要把 [0x40000000, 0x40800000) 标为保留/固件区，并保留 secmon 段（0x05000000/4 MiB）——PSCI/BL31 在系统运行期仍驻留。

## 3. 交付通道设计：SD 卡 cfgload 套件（主通道）

已证机制（E0014/E0016/E0017 + 脚本原件）：

- `bootcmd` 顺序：`bootfromsd` → `bootfromusb` → `bootfromemmc`。SD 路径 `cfgloadsd`：`fatload mmc 0:1 ${loadaddr} cfgload` 成功则置 `devnr=0, partnr=1` 并 `autoscr`——即 **TF 卡第一个 FAT 分区里放一个名为 `cfgload` 的脚本，就能在 eMMC 启动链之前接管**。
- 现行 eMMC 链两段脚本（原件已读）：stage1 把 `cfgload2` fatload 到 0x4000000 并 autoscr；stage2 把 DTB fatload 到 0x1000000、镜像 fatload 到 0x1080000、`bootm 1080000`。
- **失败语义安全**：我方脚本若未跑完或 bootm 返回，控制流回到 bootfromsd 的后续分支（找 kernel.img，无则继续）→ bootfromusb → bootfromemmc → LineageOS 照常启动。**拔卡 = 完全恢复现状**，全程零 eMMC 写入。

我方文件集（TF 卡 FAT 分区，文件名自拟、与现行不冲突）：

| 文件 | 内容 |
| --- | --- |
| `cfgload` | stage1：与现行原件同构（打印横幅 → fatload `uxcfg2` 到 0x4000000 → autoscr） |
| `uxcfg2` | stage2：`fatload mmc ${devnr}:${partnr} 1000000 uxdtb.img` → `fatload mmc ${devnr}:${partnr} 1080000 uxboot.img` → `bootm 1080000`（与 cfgload2 原件仅文件名之差） |
| `uxdtb.img` | 固件 DTB（见 §4.3 的格式注意） |
| `uxboot.img` | Android boot 镜像（见 §4） |

USB 盘同理可走 `cfgloadusb`（E0017），作为备选不首选（USB 口还要兼 fastboot/供电实验）。

## 4. 打包设计（uxboot.img）

### 4.1 起步参数：向已证参数看齐，新变量单独探

- **header_version = 0、pagesize = 2048**：头 v0 + 页 2048 是本机 CoreELEC kernel.img 的已证组合（E0014）；v1+2048 是 losboot 的已证组合（E0014）。UniXNU 工具链默认的 **pagesize = 4096 在本机未验证**（F0012 遗留项）——由探针 B 单独定案；定案前设备配置先写 2048，若 4096 被拒，`[boot_image] pagesize` 改 2048 即可（参数在设备配置里，不是工具链硬编码）。（**2026-11-29 定案，E0023/F0020：页 4096 被接受，设备配置可直接用 4096；2048 亦已实证可用。**）
- **kernel 字段** = gzip(BootShim + FD)，shim 带 ARM64 头（`requires_kernel_header = true`）。本机先例支持这个形状：losboot 的 kernel 就是 gzip 流、解压后是带 ARM64 头的镜像，bootm 打印 `Uncompressing Kernel Image ... OK` 后按头跳入（E0016）。区别仅在头里声明的跨度是 shim+FD 而非内核+BSS，机制等价。
- **ramdisk 字段** = FAT 载荷（§1 契约 3/4）：大小取 512 字节整数倍；boot.json 的 `ramdisk_bytes` 须非零（uefi-firmware.md 的排查清单）。

### 4.2 append_dtb：本机取 false，DTB 走 cfgload

UniXNU 默认把 DTB 追加在 kernel gzip 流之后（给高通引导器找的）。**Amlogic bootm 不看 kernel 字段尾部的 DTB**——它用的是 0x1000000 处预载的 DTB（经 multi-dtb 工具、叠加 dtbo 后重定位到 0x1ffe5000 再经 x0 交出，E0016）。所以本机设计：`append_dtb = false`，固件 DTB 由 uxcfg2 fatload 到 0x1000000（与 losdtb 同路）。BootShim 透传的 x0 正是 bootm 处理完的那份 FDT（含 /chosen，见 §5），即 Mu-Silicium SEC 要保存的 "incoming FDT"，链路自洽。

### 4.3 DTB 格式注意（未定项）

bootm 对 0x1000000 的 DTB 走 Amlogic multi-dtb 工具（E0016 日志：`Single dtb detected`、`find 1 dtbos`、`Apply dtbo 0`）。

**（2026-11-29 更正与关闭，E0021/F0018）**：本节初稿称 losdtb.img 为“含 dtbo 的多 DTB 容器”、裸 FDT 能否被接受未验证——探针 A 实测推翻并关闭此项：losdtb.img 与 CoreELEC 的 dtb.img 经 `fdt addr` 直接验证**均为裸 FDT**，且 dtb.img 完整走完 staged bootm 的 multi-dtb 步骤无报错。结论：**我方固件 DTB 用裸 FDT（dtc 直出）即可**，无需多 DTB 打包。

## 5. /chosen 交接：旧判断存疑，新证据指向"bootm 已经在写"

F0012 的遗留判断是"Amlogic bootm 不写 /chosen initrd 属性"（源自 E0011/E0014 的文档对照推断）。**2026-11-29 的一手日志与之矛盾**（本设计复核 E0016 时发现）：

- bootm 打印 `Loading Ramdisk to d3cb5000, end d3e4b436 ... OK`（把 ramdisk 放到自选地址）；
- 内核在 1.697s 打印 `Freeing initrd memory: 1624K`——1624K 与 ramdisk 实际大小（1,664,054 B）吻合。arm64 内核获得 initrd 地址的**唯一**通道就是 FDT /chosen 的 `linux,initrd-start/end`；内核释放了它，说明 bootm 交出的那份 FDT（0x1ffe5000）里**写了**这两个属性，且属性名与 UniXNU 契约要求的完全相同（§1 契约 3）。

据此把 F0012 的该分项标记为**待复核**（已在 FINDINGS.md 原处标注，PLAN.md 阶段 2 的对应表述同步标注）。若探针 A 证实，这条曾被认为是阶段 2 难题的交接**自动成立**：我方镜像的 ramdisk 字段会被 bootm 同样处理，UEFI 的 RamDiskDxe 直接能用。

**探针 A 实测更新（2026-11-29，E0021/F0018）**：探针 A 已执行——bootm 的 **fdt 阶段不写 /chosen**（losdtb 流程最终 FDT 无 /chosen 节点；dtb.img 流程 /chosen 为空节点）。但这还不能否定全流程：U-Boot 的 initrd 属性写入由 `fdt_initrd()` 在 **OS_PREP 阶段（`bootm prep`）**执行，位于 fdt 阶段之后、go 之前，探针 A 的白名单止于 fdt 阶段。结合内核释放等量 initrd 的证据（E0016），“完整流程（含 prep）会写 /chosen”仍是优势假设，待探针 A2 定案（见 §6）。

**探针 A2 实测关闭（2026-11-29，E0022/F0019）**：`bootm prep` 后 /chosen 出现 `linux,initrd-start = 0xd3b1f000`、`linux,initrd-end = 0xd3cb5436`，与 prep 阶段的 ramdisk 落点逐字一致、区间长 1,664,054 B 与 ramdisk 实际大小分毫不差。**定案：完整 bootm 流程写 /chosen，第 1 层交接按原契约成立，本节备选方案全部不需要。** 附带注意（staged 语境）：prep 会重新装载 ramdisk 并再次搬移 FDT，fdt 阶段地址不是最终值；真实单次 `bootm` 流程中载荷端以其收到的 FDT（x0）内 /chosen 为准——UniXNU 的设计正是如此。

若探针 A 否定（例如 bootm 只对 Linux 内核镜像写、对 shim 头不写——机制上 bootm 在跳入前统一做 FDT fixup，不太可能分镜像类型，但以实测为准），备选按成本排序：

1. uxcfg2 里在 bootm 前用 `fdt` 命令手工写 /chosen（本机 U-Boot 有 `fdt` 命令，E0017）：需我方 DTB 预留填充空间（E0017 见过原厂 DTB `FDT_ERR_NOSPACE`，我方 DTB 用 dtc 预留足够 slack 即可），且 ramdisk 改由脚本 fatload 到**固定地址**、镜像 ramdisk 字段置空——地址在打包期已知，/chosen 写常量。
2. 把 /chosen 在打包期直接写进 DTB 文件（同上固定地址方案，连运行时 fdt 命令都不需要）。
3. 改 BootShim 在重定位 FD 前补写 /chosen（要动 shim 代码，最后 resort）。

## 6. 探针序列（每项单独批准、单独任务书）

### 探针 A：分阶段 bootm 检查 /chosen + 裸 FDT 接受度（提示符会话，只读，不 `go`）——已执行（2026-11-29，E0021/F0018）：裸 FDT 问题关闭；/chosen 问题收窄至 prep 阶段，转探针 A2

- 做法：在 U-Boot 提示符下按现行参数 fatload losdtb.img 与 losboot.img 到 0x1000000/0x1080000，依次 `bootm start`、`bootm loados`、`bootm ramdisk`、`bootm fdt`（分阶段子命令存在，E0017），记下 `Loading Device Tree to ...` 的地址后 `fdt addr <该地址>`、`fdt print /chosen`，核对 `linux,initrd-start/end` 是否存在且与 `Loading Ramdisk to` 的地址一致。第二遍把 DTB 换成 CE_FLASH 里的 CoreELEC `dtb.img`（裸 FDT 候选）重做 staged 流程，看 multi-dtb 步骤是否报错。全程不发 `bootm go`，结束断电。
- 成功判据：/chosen 里有正确的 initrd 起止 → §5 主判断成立；裸 FDT 被接受 → §4.3 关闭。
- 失败含义：走 §5 备选 1/2 设计；裸 FDT 被拒 → DTB 按多 DTB 格式打包。
- 风险：staged bootm 不启动内核、不写任何介质；唯一动作是内存里的装载与 FDT 处理，断电即清。低。

### 探针 A2：加 `bootm prep` 后复查 /chosen（提示符会话，只读，不 `go`）——已执行（2026-11-29，E0022/F0019）：交接成立，本项关闭

- 做法：重复探针 A 第一遍的装载与 staged 序列（losdtb+losboot 至 `bootm fdt`），随后发 `bootm prep`（若它要求先走 cmdline/bdt 阶段，按报错提示补发 `bootm cmdline` 后再 prep，全部记录），再对最终 FDT 地址 `fdt print /chosen`。
- 成功判据：/chosen 出现与 `Loading Ramdisk to` 一致的 `linux,initrd-start/end` → 全流程交接成立，F0012 分项正式更正。
- 失败含义：prep 后仍无 → 旧判断成立，转 §5 备选方案。
- 风险：prep 只做跳入前的 FDT/命令行收尾处理，不交出控制权；仍以断电结束。低。

### 探针 B：pagesize 4096 接受度（SD 卡，stub 镜像）——已执行（2026-11-29，E0023/F0020）：两遍均成功、页 4096 被接受、SD 链端到端实证，本项关闭

执行补记：首包脚本镜像缺 Amlogic 8 字节数据前缀被 autoscr 静默忽略（attempt2），经老板授权由本地 agent 补头修正后两遍一次成功——本机一切脚本镜像的数据必须是 `[BE32 文本长度][4×00][文本]` 格式（E0023 定规，打包工具 package.py 已修正）。stub 实测以 x0=0x1ffe5000 收到最终 FDT；其 ARM64 头 image_size=0x10000、flags=0xa 两遍均被 bootm 接受。

- 做法（主机侧先行）：写一个最小 AArch64 stub（带 ARM64 头、入口只做一件事：向 UART0 0xff803000 写一个可辨识字符串后自旋），按两组参数各打一个 Android 镜像（v0/页 2048 对照组、v0/页 4096 实验组；kernel 为 stub 的 gzip 或裸置、ramdisk 为 512B 空文件占位），连同 §3 的 uxcfg2/uxdtb（DTB 用 losdtb 副本占位）放上 TF 卡，插卡上电。
- 成功判据：对照组串口出现 stub 字符串（先证明整条 SD 链与 stub 本身可用）；实验组同样出现 → 4096 被接受，设备配置可沿用 UniXNU 默认。实验组无输出且 bootm 报错/返回 → 4096 被拒，配置定 2048。
- 失败含义：都无输出 → 先查 SD 链（拔卡应回 LOS；串口看 cfgload 横幅是否出现，逐级定位）。
- 风险：stub 不碰任何外设与介质；bootm 失败自动回落 LOS 启动（§3 失败语义）。低。

### 探针 C：shim-only 镜像（待 Mu-Silicium 平台包有最小 FD 后）

- 用真实 BootShim（FD_BASE=0x40000000/FD_SIZE=0x800000）+ 最小 FD（只求 SEC 在串口出字）打包，按 §3 上卡启动；判据：串口出现固件侧输出且 FD 落点与内存图一致。这是 PLAN.md 阶段 1 验收门的本体，不在本设计展开。

## 7. 未定项与风险清单

| 项 | 状态 | 关闭方式 |
| --- | --- | --- |
| /chosen 是否由 bootm 写入 | 已关闭：prep 阶段写入且与 ramdisk 落点逐字一致（E0022/F0019） | — |
| pagesize 4096 是否被接受 | 已关闭：被接受，与页 2048 行为逐行一致（E0023/F0020） | — |
| 裸 FDT 能否过 multi-dtb 步骤 | 已关闭：裸 FDT 可直用（E0021/F0018） | — |
| bootm 对 shim 头 image_size 的跨度检查口径 | 部分关闭：stub 头（image_size=0x10000、flags=0xa、text_offset=0x1080000）两遍均被接受（E0023）；真实 shim 的 MB 级跨度待探针 C | 探针 C |
| FD 内部内存图（UEFI 自身 RAM 区、载荷保留区） | 固件移植内部事务 | 阶段 1 平台包设计时定 |
| fastboot boot 是否被锁拒 | 与主通道无关，不再阻塞 | 搁置（F0016） |

## 8. 与 PLAN 的衔接

- 本设计关闭 PLAN 阶段 2 待办中"FD 基址/大小与本机内存图不冲突"一项（§2.2 已定值）；"/chosen 替代方案"一项改为"先探针 A 定案、大概率不需要替代方案"。
- 阶段 1 的最小 EDK2 固件目标不变；本设计的 FD 落点与打包参数即其输入。

（WP4 补记，2026-11-30，notes/12：产物有效页长实为 2048——build_uefi.py 的 mkbootimg 参数映射无 pagesize 项，toml 的 4096 从未生效。2048 与 4096 均已实证（F0020），设计结论不变，产物按 2048 出厂。另 WP4 修正了 toml 的 kernel_addr 折算错误，见 notes/12 §1。）
