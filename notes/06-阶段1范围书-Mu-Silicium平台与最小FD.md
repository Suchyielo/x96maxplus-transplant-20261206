# 06 · 阶段 1 范围书：Mu-Silicium Amlogic 平台包与最小 FD

- 日期：2026-11-29。状态：**范围书**——老板已批准撰写（2026-11-29）；本文不构成对拉取外部代码或在 lingling 上安装工具的批准，那两项在 §9 单独报批。
- 目的：把 PLAN.md 阶段 1（UEFI 固件，本项目最硬一段）落成可执行范围：最小平台包构成、仓库与构建安排、工作包序列与每包验收门、风险与未决的关闭方式。
- 依据（开工前按规则 5 复读全文）：PLAN.md 阶段 1、`notes/04-第1层交接设计`（全文）、`notes/05-硬件输入表`（全文）；UniXNU 克隆 `docs/porting/uefi-firmware.md`、`docs/concepts/boot-chain.md`（2026-11-29 已逐字读完）；E0024（Mu-Silicium 结构多源枚举）、F0008、F0010、F0020。

## 1. 目标与验收门

**目标**：在 Mu-Silicium 树内从零建立 Amlogic 平台支持与 X96max+ 板级包，产出一个最小 UEFI 固件（FD），经 notes/04 定案的 SD cfgload 通道由 bootm 送入，在串口出字。

**验收门 = 探针 C**（notes/04 §6 已定义）：串口出现固件侧输出（SEC/DXE 横幅或 UEFI shell），FD 落点 0x40000000 与内存图一致；全程拔卡回滚、零 eMMC 写入。

**本阶段非目标**：eMMC 驱动、GOP/显示输出、以太网、UniXNU 应用与 DarwinBoot（阶段 2）、tvOS 任何内容。阶段 1 后半设第二里程碑 M2（§8 WP6）：RamDiskDxe 读到 /chosen 载荷——它是与阶段 2 的接口，不在探针 C 门内。

## 2. 已定输入（不再讨论，均为实证定案）

| 项 | 定案 | 依据 |
| --- | --- | --- |
| FD 落点 | FD_BASE = 0x40000000，FD_SIZE = 0x800000（预留 8 MiB，实际预计 3–6 MiB） | notes/04 §2.2 |
| 打包参数 | Android 头 v0、pagesize 4096（2048 亦可）、kernel = gzip(BootShim+FD)、shim 带 ARM64 头（requires_kernel_header=true） | notes/04 §4.1；E0023/F0020 |
| DTB 通道 | append_dtb = false；固件 DTB 由脚本 fatload 到 0x1000000，须为**裸 FDT**，且声明保留 [0x40000000, 0x40800000) 与 secmon 段 | notes/04 §4.2/§4.3；E0021/F0018 |
| 载荷契约 | ramdisk 字段 = FAT 载荷；bootm 在 prep 阶段写 /chosen 的 linux,initrd-start/end，RamDiskDxe 据此发布块设备——契约成立，无需替代方案 | E0022/F0019 |
| 入场交接 | bootm 跳入时 x0 = 最终 FDT 地址（实测 0x1ffe5000）；Mu SEC 须按契约把该地址存入 HOB（GUID DAEE82E6-…，见 E0011） | E0023/F0020；E0011 |
| 控制台串口 | meson-uart @ **0xff803000**，115200 8N1；探针 B stub 已在此地址实测打印成功（WFIFO +0x0、STATUS +0xc、TX_FULL 位 21） | E0025；E0023 |
| 中断 | GICv2：GICD 0xffc01000、GICC 0xffc02000（尺寸口径见 §6）；架构定时器 PPI 13/14/11/10 | E0025 |
| 内存禁区 | secmon 0x05000000/4 MiB（BL31 驻留，禁碰）；ramoops 0x07400000/1 MiB；meson-fb 0x7f800000/8 MiB；U-Boot 运行时区 0xd3c00000 以上诸区（notes/05 内存图全表） | E0025；E0016 |
| 启核 | PSCI 0.2（BL31 提供），多核在最小 FD 阶段只需主核，SMP 后置 | E0025 |
| 脚本格式 | 一切 autoscr 脚本镜像数据必须带 Amlogic 8 字节前缀 `[BE32 文本长度][4×00][文本]`，package.py 已按此修正 | E0023/F0020 |

## 3. 最小平台包构成（范围本体）

布局按 Mu-Silicium 的 `Silicon/` 惯例新建 **`Silicon/Amlogic/`**（厂商目录实证为五家，E0028 已补正 E0024 的三家口径；包名 **Sm1Pkg 定名**（2026-11-29，E0029：SoC 包以 SoC 名命名是通例——KailuaPkg、MT6768Pkg，SM1 照此）。

**必需（探针 C 门内）**：

1. **SEC/PEI 平台支撑**：入场代码（接收 x0 的 FDT、按 Mu 契约存 HOB）、内存初始化——按 §2 内存图向 UEFI 报告 DRAM 与保留区、设栈与堆。这是平台包里唯一必须从零写的核心件。
2. **GICv2**：Mu_Basecore/ArmPkg 自带 ArmGicDxe，平台只供基址与 PCD，不写驱动。
3. **架构定时器**：ArmPkg 通用件，PPI 号按 E0025 填。
4. **串口控制台**：meson-uart 的串口库 + SerialDxe。寄存器接口极简且打印路径已由探针 B 实证（E0023），是平台包里第二个自写件，量小。
5. **DXE 核心与基础服务**：Mu 通用件，平台只做 DSC/FDF 装配。
6. **板级包**：X96max+ 的 DSC/FDF + 固件 DTB 源（dts），照 uefi-sheng 的 Platforms 结构裁（E0024 情报；WP0 逐字读其实物后定稿）。

**M2 追加（探针 C 之后）**：UniXNU.inf / UniXNUDxe / UniXNURamDiskDxe / DiskIoDxe / FatPkg 进 FD，验证 /chosen 载荷被读到（模块清单出 uefi-firmware.md，2026-11-29 已读）。

**明确后置（不进本阶段）**：

- **eMMC 驱动**：meson-mmc-sm1 @0xffe07000 是 Amlogic 私有控制器、非标准 SDHCI，Mu 无现成件；最小 FD 与 M2 都不需要它（载荷在 RAM 里）。阶段 3 上存储时再自研/移植，届时单独立项。
- **GOP/帧缓冲**：阶段 3 显示路径议题（U-Boot logo FB 0x3d800000 的交接可能性在那时评估）。
- **时钟/电源全量驱动**：最小 FD 沿用 BL31/U-Boot 留下的时钟状态、不主动改时钟树（假设；串口与定时器两处分别由 E0023 实测与 DT cntfrq 兜底，WP2 复核）。
- **SMP 多核**：UEFI 阶段单核足够；XNU 启核走 PSCI，是阶段 2/3 的事。

**复用原则**：GIC、定时器、MMU 库、DXE 核心等 Mu_Basecore/ArmPkg 通用件一律复用；自写只限 Amlogic 特有件（SEC 入口、内存图、串口、板级配置），把从零面压到最小。

## 4. 仓库与目录规划

- **`uefi-x96maxplus`**：设备固件仓（照 UniXNU 的 `uefi-<device>` 惯例，项目 `src/README.md` 已预留此名）。**分叉基点已定（2026-11-29，notes/07 §5 问题 1，E0029）**：直接分叉 uefi-sheng@`4e782bdc`——fork 相对上游约 120 行的增量恰是 UniXNU 交接契约本体，从上游重造易漏；高通部分与 Amlogic 包天然隔离，剥离推迟到骨架跑通后单独做。实施细化见 notes/09。
- 工作副本放 Muse VM 的本项目 `src/` 下（逐字阅读与文本编写在本机做）；**构建在 lingling**（§5），构建副本届时按构建任务书同步到 `D:\caogao`。
- UniXNU 本体两仓（`UniXNU-s905x3-common`、`UniXNU-x96maxplus`）是阶段 2 的事，本阶段不建。

## 5. 工具链与构建（lingling）

- 构建形态（**2026-11-29 更正**，notes/07 §6）：不是直调 EDK II `build`——官方形态是在 UniXNU 仓里执行 `./unixnu build firmware --uefi <设备仓>`，由 UniXNU 驱动跑 preflight、初始化子模块、打板级 patch，再以 AARCH64/CLANGPDB 与板级 defines（含设备配置里的 FD base/size）调用 EDK II build，事后回滚 patch 并校验 FD（uefi-firmware.md 的 Build 节 + uefi-sheng README 当日现查双证）。FD_BASE/FD_SIZE 的定案值不变，注入点是设备配置（Resources/Configs 的 toml）而非命令行。
- **构建主机定 lingling**。依据是 2026-11-29 的实测对照：同一套备份分析在 Muse VM 上 70 余分钟未完成、在 lingling 上 87 秒全清（E0026）；EDK II 构建是 CPU 重活，不用 Muse VM 当构建主机（其定位是阅读、编写、判读）。
- 构建走已定型的分工：Muse 出构建任务书 → 本地 agent 在 lingling 执行 → 产物与日志交回 Muse 判读。产物先过**主机侧验收门**（FD 生成、体积 ≤ 8 MiB、打包后 package.py 全套校验：头字段、gzip 回环、脚本 CRC——探针 B 已证流程）才进上机探针。
- **环境已定（2026-11-29，E0029）：WSL2（Linux）构建**——setup_env.sh 只有 Linux 包管理器路径，无 Windows 原生路；包单与 pip 单见 notes/09 §3。lingling 上 WSL2 是否已启用仍未查，列为构建任务书第一步只读检查，缺什么先报批再装（沿用"不擅自安装"规矩）。

## 6. 风险与未决（逐项给关闭方式）

| 项 | 性质 | 关闭方式 |
| --- | --- | --- |
| 入场异常级（EL）与 MMU/缓存状态未知：bootm 跳入时 shim 处于哪个 EL、缓存与 MMU 是何状态，探针 B stub 未读 CurrentEL | 未知项，SEC 入口写法取决于它 | WP0.5 微型探针：扩展 stub 读 CurrentEL/SCTLR_ELx 串口打印（SD 卡、只读、拔卡回滚）；或 WP2 写 SEC 时以探针 C 实测兜底——优先 WP0.5 先关。**（2026-11-29 研读后降级，E0029：fork 的 SEC 核心已实证 EL1/EL2 运行时双支持——入口以 EL1_OR_EL2 宏分流、EL2 另有 SetupExceptionLevel2 处理 HCR/CPTR——SEC 结构不再取决于入口 EL；WP0.5 改为确认性测量，不再阻塞 WP2，仍建议在 WP2 动笔前顺手测掉留档）**。**（已测，2026-11-29：E0030/F0021——入口 EL=2、SPSel=1，本行关闭）** |
| GICC 尺寸口径：DT 写 0x100，GIC-400 常规 0x2000 | E0025 已标注的口径冲突 | WP2 以 GIC-400 架构手册为准填 PCD 并在注记中标明与 DT 的出入；必要时提示符会话只读 GICC 寄存器验证 |
| Mu 平台层代码对 GICv3 的偏好：ArmPkg 通用件 v2/v3 双支持，但 Silicium 平台层未逐字读 | 未知项 | WP0 逐字读 Mu-Silicium 平台层与 PCD 后定；若有 v3 假设，平台包绕行或打补丁，记录进 changes/ |
| SMMU/DMA 一致性：DT 未见 iommu 节点（E0025） | 本阶段无 DMA 设备（串口/定时器皆 PIO），不受影响 | 阶段 3 eMMC 立项时再查，不在本阶段关 |
| FD 体积超 8 MiB | 最小集预计 3–6 MiB（notes/04 估算） | 先裁 DXE 组件（M2 内容后移）；扩容至 16 MiB 在内存图上无冲突（0x40800000 以上仍空闲，纸面判断）——动 FD_SIZE 前重走 notes/04 复核并记 changes/ |
| 时钟树假设（沿用引导链状态）不成立 | 假设 | WP2 首构建后以串口输出波特率正确性与定时器走时实测验证；不成立则把 meson 时钟最小初始化加入平台包（范围增项，先报老板） |

## 7. 垫脚路线评估（PLAN 阶段 1 备选项的结论）

- **主线 U-Boot（odroid-c4）自带 EFI 当垫脚：不取。** 理由：①换引导器必须写 bootloader 分区，违背本项目"不动现有可启动系统、全程可回滚"的总原则，且 Tow-Boot 已注明该路线的 UEFI boot 有问题（F0008）；②阶段 2 的契约是 Mu-Silicium FD + UniXNU DXE 应用 + RamDiskDxe 读 /chosen，主线 U-Boot 的 EFI 实现承接不了这条链，垫脚垫不到正路上；③本机 cfgload+bootm 通道已全实证（F0020），换引导器只增风险不减工作量。
- **"最小 EDK2 出字"与"完整 Mu 平台"二选一：合并。** 结构按 Mu-Silicium 布局建（日后不返工），内容按 §3 最小集裁（先出字、后 M2），即本范围书的方案。

## 8. 工作包序列（每包一门，不过门不进下一包）

| 包 | 内容 | 验收门 |
| --- | --- | --- |
| WP0 | 拉取并逐字读 Mu-Silicium 上游与 uefi-sheng 参考仓（来源/commit 钉死后单独报批，§9）；读其 AGENTS.md、构建文档、一块 Qualcomm 板的 DSC/FDF 全文；顺带以文件级清单关闭 F0010 残项 | 读完清单与关键结论记入 notes/07（暂名），拉取物 hash/版本入 INVENTORY |
| WP0.5 | 入场状态微型探针（任务书 → 本地 agent；SD 卡 stub 打印 CurrentEL 等） | **已完成（2026-11-29，E0030/F0021）：实测 EL=2、SPSel=1（SP_EL2）**，一次成功、拔卡回滚验证通过（原为确认性测量，E0029 降级后执行） |
| WP1 | 仓库骨架：uefi-x96maxplus + Silicon/Amlogic 空包 + 板级 DSC/FDF | 主机门：空 FD 构建通过 |
| WP2 | 平台最小件：SEC 入口 + 内存图 + 串口库 | 主机门：FD 链接成功、体积 ≤ 8 MiB |
| WP3 | DXE 最小集：GIC/定时器/控制台装配进 FD | 主机门：同上 + 组件清单核对 |
| WP4 | 打包：BootShim（FD_BASE/FD_SIZE 按定案）+ uxboot.img / uxdtb.img / cfgload 脚本套件 | 主机门：package.py 全套校验通过 |
| WP5 | **探针 C**（任务书 → 本地 agent，SD 上机） | **阶段 1 验收门**：串口出现固件输出 |
| WP6 | M2：UniXNU/RamDiskDxe/DiskIo/FAT 进 FD，/chosen 载荷打通 | 串口/日志证实载荷 toml 被读到；与阶段 2 衔接 |

## 9. 待老板批准事项（不在本文预授权内）

1. **WP0 拉取清单**：Mu-Silicium 上游仓库与 uefi-sheng 参考仓的确切来源与 commit——Muse 先核实来源、把清单（仓库 URL、commit、体积、放哪台机器）单独报批后才拉。
2. **lingling 构建环境**：若检查发现缺 LLVM/Clang、WSL2 等，逐项报批再装。
3. WP0.5/WP5 两次上机探针各自的任务书，沿用既有规矩逐项批准。
