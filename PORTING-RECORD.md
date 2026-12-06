# 移植记录（PORTING RECORD）

- 体例仿 UniXNU `porting.toml`（E0013）：14 个必填领域，每领域记 status / inputs / findings / limits / next_action / evidence。
- status 口径：`planned` / `implemented` / `host-verified` / `device-verified` / `not-applicable`（定义见 METHOD.md 第 9 条）。
- 更新纪律：任何代码/配置改动，同步更新受影响领域的 findings 或 evidence 与本表。
- 初始版：2026-11-28。所有领域目前均为 `planned`（尚无一行本项目代码），但多数领域已有取证输入。

| # | 领域 | status | 已有输入（证据） | 当前 limits | next_action |
|---|---|---|---|---|---|
| 1 | Configuration 配置 | planned | 目标仓库结构已定（PLAN 阶段 2）；UniXNU 模板在 `src/UniXNU/examples/device/`（E0010/E0013） | SoC 仓库、设备仓库均未创建；OS profile 未选定（先 iPadOS 17.7.11 假设） | 阶段 0 完成后按 soc-support.md §3 建仓骨架 |
| 2 | Firmware and boot 固件与启动 | device-verified | bootm 两条 AArch64 先例（CE 头 v0/lzop、LOS 头 v1/gzip）；cfgload 链是唯一已验证通道；storeboot/imgread 路径失效（E0014/F0012）；UniXNU 第 1 层形态（E0010）；22 分区全表与 bootcmd 链（E0015/ANALYSIS §2–3）；CE_FLASH 在 U-Boot 里是 mmc 1:15，U-Boot 无 fatwrite，当前在用镜像即 192 MiB 版 losboot（E0015）；2026-11-29 冷启动全程实测与上述记录逐项吻合（E0016/F0013）；阶段 B 已完成 env/分区/命令面对账（E0017/F0014）：printenv 全文与既有记录一致，**fastboot 存在、bootefi 不存在、booti 存在**，mmc part 22 项与分区表一致，CE_FLASH 上 CE 与 LOS 两套并存 | Mu-Silicium 无 Amlogic 平台（F0010）；BootShim FD 基址/大小未设计、/chosen 交接未解（两项均已关闭：notes/04 定值 FD_BASE=0x40000000/8 MiB；E0022/F0019 定案 /chosen 成立）（且原厂 DTB 有 FDT_ERR_NOSPACE、无写入余量，须自备带 padding 的 DTB，E0017）；fastboot 通道已打通（E0019/F0016）：WinUSB 已持久绑定，devices/getvar/continue 均可用；但 getvar 显示 secure:yes、unlocked:no，fastboot boot/flash 大概率被锁拒绝；continue 后内核卡死已判别（E0020/F0017）：与供电无关，是 fastboot→continue 路径所致，退出 fastboot 用断电不用 continue；ANALYSIS §9 风险 #1 已由 E0016/F0013 排除 | 第 1 层纸面设计已完成（notes/04：FD_BASE=0x40000000/8 MiB、SD cfgload 套件 uxcfg2/uxdtb/uxboot、头 v0/页 2048 起步、append_dtb=false）；探针 A/A2 已执行（E0021/E0022，F0018/F0019）：裸 FDT 可直用、/chosen 交接定案成立，探针 B 已执行（E0023/F0020）：页 4096 被接受、SD cfgload 链端到端实证（非 Linux 载荷以 x0=0x1ffe5000 收到 FDT），第 1 层设计全部定案；下一步进入 PLAN Stage 1（从零搭 Mu-Silicium Amlogic 平台包与最小 FD，验收门为探针 C）；脚本镜像打包必须带 Amlogic 8 字节前缀（E0023 定规，package.py 已修正）；fastboot boot 拒绝探针搁置 |
| 3 | CPU and interrupts CPU 与中断 | device-verified | S905X3 = 4×Cortex-A55（ARMv8.2-A），64 位内核已实证可跑（E0014⑤）；losdtb 全树解析已成文《硬件输入表》（notes/05，E0025） | 已成表（notes/05）；DT 的 cpu compatible 写 cortex-a53 与实际 A55 不符（模板复用，E0025），以硅片为准 | 已完成（notes/05，E0025）；SMMU/DMA 项见表内未定栏；GICv2 后端经探针 J 日志级真机验证（E0057/F0048：中断控制器注册 + 线程调度走完）；SMP 多核未启（smp=1 未加，待后续） |
| 4 | Memory and DMA 内存与 DMA | planned | RAM 4 GB（实测 MemTotal 3,819,336 kB，E0005）；现有装载地址图：DTB 0x1000000、kernel 0x1080000、stage2 0x4000000（E0011/E0014） | 保留区已整理成表（notes/05，E0025）；SMMU/DMA 宽度未查 | 硬件输入表已成文（notes/05）；FD 选址已定（notes/04）；SMMU/DMA 宽度留 Stage 1 平台设计时核 |
| 5 | Storage and root 存储与根 | host-verified | eMMC BWBD3R 32 GB、分区几何完整（E0004）；WP12 契约全链已读通（notes/35）；审计自产 + 参考对象逐槽印证（notes/36）；kernel3 带 RamBlock+绑定构建成功（E0058）；桩盘双验 + 探针 K 干装 57/57（notes/37） | XNU 侧 eMMC 块驱动未评估；真 APFS 根卷承载待 WP12c 设计；live metaclass 布局未验（notes/36 §2） | 探针 K 上机验存储链 → WP12c 承载设计 |
| 6 | Display 显示 | planned | HDMI 2160p60 输出、HKC X41Q 面板（E0005）；U-Boot 阶段 logo 显示路径存在（preboot imgread pic logo） | 固件能否保住帧缓冲给 GOP 未知；XNU 侧显示驱动未评估 | 阶段 1 时验证帧缓冲交接；先 GOP 路线（PLAN 阶段 3） |
| 7 | Input 输入 | planned | 红外遥控（IR 接收在板）、HDMI CEC（盒子侧已就绪、电视侧待开，见 tvbox LOS24BF 记录） | XNU 侧无现成路径；tvOS 的遥控交互模型待阶段 4 评估 | 后置至阶段 5 |
| 8 | GPU | planned | Mali-G31 **MP1（单核，r0p0）**（F0006 已更正，E0015）；同代 G52 先例 merlinx 内核层已通、无任务跑通；G57 先例 e5 已出桌面但慢（E0012/F0010）；VPU 解码栈全是 Amlogic 私有件（amvdec_*.ko + libOmx + UVM 分配器，4K 靠内核二进制 patch，E0015），XNU 侧无现成接口 | 需自研 MaliG31 内核后端 + PanVK/Metal 适配，无现成件；VPU 硬解亦需从零写驱动，比 GPU 缺口更深 | 阶段 5；先以帧缓冲显示为默认，GPU 后置；VPU 单列进阶段 0 硬件输入表 |
| 9 | Network 网络 | planned | 有线 RTL8211F 千兆（Android 侧实测 1–4 ms，E0014）；Wi-Fi/BT = RTL8822CS SDIO（E0005/F0003）；8822cs.ko 自编方法已验证（LineageOS 4.9.337 源码树 + /proc/config.gz + clang 19，vermagic 匹配、无需换内核），固件 rtl8822cs_fw/config 出处已定位（E0015） | UniXNU 文档无有线以太网路径、Wi-Fi 仅高通参考（F0010）；XNU 驱动均需自研 | 阶段 5；有线优先于无线 |
| 10 | Cellular 蜂窝 | not-applicable | 本机无调制解调器 | — | — |
| 11 | Audio 音频 | planned | HDMI PCM 2ch 已实证（Android 侧）；光纤/AV 口在板（E0001） | XNU 侧音频路径未评估；DTS/TrueHD 在 Android 侧亦未通（框架映射问题） | 阶段 5，随显示/HDMI 一起 |
| 12 | Power 电源 | planned | 待机/发热基线：无内核时 u-boot 空转发热（E0014，UART-SOP 有管理要求）；Android 侧首节流点 60 °C，空载 SoC 45.5 °C（E0015/OPTIMIZE） | PSCI/时钟/电源域在固件层未做 | 阶段 1 固件工作的一部分 |
| 13 | Image assembly 镜像组装 | planned | IPSW 可公开下载（F0007）；UniXNU 打包流程与范例参数已知（E0010）；本机已验证的 Android 镜像打包/校验方法在 fxjl/scripts（E0014⑥） | tvOS profile 不存在（F0007）；头 v0/页 4096 组合未测（页 2048 有先例） | 阶段 2 起，先用现成 iPadOS profile |
| 14 | Diagnostics 诊断 | device-verified | 串口方案成熟：CH340/COM3/115200 8N1、不接 3.3V、SOP 与采集清单齐全（E0014、tvbox 串口清单）；UniXNU log-capture 指南已读（E0012）；阶段 A 冷启动全程日志已归档 `logs/serial-20261129-coldboot.log`（172,245 B，E0016/F0013）；阶段 B 已由 lingling 本地 agent 按任务书一次完成（E0017/F0014）：提示符 `g12a_u212_v1#`、15 条只读命令全获，日志归档 `logs/serial-20261129-uboot-prompt.log`（30,430 B）+ meta/说明 | 远程 SSH 路径抢 1 秒倒计时窗口不可靠（时延与会话稳定性），后续串口交互默认走本地 agent 任务书模式 | 后续串口会话（如 fastboot/booti 实测）按需以任务书形式下发本地 agent 执行 |

## 变更日志

- 2026-11-28：初始版建立，14 领域按现有证据填充。
- 2026-11-29：E0015（fxjl 剩余五篇补读完）——领域 2（分区全表/bootcmd 链/CE_FLASH mmc 1:15/无 fatwrite/store 注入风险）、8（GPU 更正为 MP1；VPU 私有栈无现成接口）、9（8822cs.ko 自编方法与固件出处）、12（空载 45.5 °C）更新；F0006 的 MP1/MP2 待复核已更正为 MP1。
- 2026-11-29（续）：探针 B 执行完毕（E0023/F0020），领域 2 第 1 层全部定案；E0024 补核 Mu-Silicium `Silicon/`（多源枚举无 Amlogic）；E0025 losdtb 全树解析成文《硬件输入表》（notes/05），领域 3/4 输入补齐。阶段 0 仅剩 GPU 核数终定一项未闭合。
- 2026-11-29（续2）：五件备份全面分析完成（E0026/E0027，Muse 的脚本在 lingling 上由本地 agent 运行，87 秒四节全 OK）：领域 2 基线补强——env.img 121 对与 E0017 printenv 逐项一致（env 分区无漂移）、vbmeta 为 algorithm=NONE 的桩（AVB 未启用）、bootloader.img 内 BL2 g1bf2b53/BL31 g4fc40b1/U-Boot 2015.01 (Aug 17 2020) 与串口实测互证；F0004 的 ro.soc.model 疑点结案（odm build.prop 从 odroidc4 vendor.prop 写死 AMLS905Y3，非硬件读数）；F0005 的 CoreELEC 版本定案 21.3-Omega（两代备份同版、同一套 CE 安装沿用）；E0027 tombstone 实证 LOS 蓝牙崩溃（10 份文本中 8 起与蓝牙相关）。
- 2026-11-29（续3）：阶段 1 范围书成文（`notes/06-阶段1范围书-Mu-Silicium平台与最小FD.md`，老板批准撰写）：领域 2 进入实施规划——最小平台包构成定案（自写限 SEC 入口/内存图/串口/板级配置，GIC/定时器/DXE 核心复用 Mu 通用件；eMMC/GOP/以太网后置）、构建主机定 lingling、垫脚路线评估（主线 U-Boot EFI 不取）、工作包 WP0–WP6 各设验收门（WP5 探针 C = 阶段 1 验收门）。下一步：WP0 拉取清单（Mu-Silicium 上游 + uefi-sheng，来源/commit 钉死）单独报批。
- 2026-11-29（续4）：WP0 拉取完成（E0028，老板批准 notes/07 清单后执行）：uefi-sheng@`4e782bdc`（4.2 GB）与 Mu-Silicium@`30cadfb4`（5.0 GB）克隆至本项目 `src/`，HEAD 逐字核对一致；Mu-Silicium 子模块全部定版，uefi-sheng 仅 libspdm 测试脚手架 3 处偏差（已登记，不在构建/研读路径）；F0010 残项关闭（`Silicon/` 五家逐文件枚举、Amlogic 零命中）。两树只读研读，下一步按 notes/07 §3 阅读计划执行并回填 §5 三问（分叉基底 / UniXNU 版本兼容 / 构建环境形态）。
- 2026-11-29（续5）：WP0 研读完成（E0029，底稿 notes/08）：入口契约实物闭合（fork 的 ModuleEntryPoint 存 x0 → Sec 建 entry-arg HOB → 板级 DXE/RamDiskDxe 消费）；SEC 核心 EL1/EL2 双支持实证，领域 2 的 WP0.5 风险降级为确认性测量（notes/06 已更正）；notes/07 §5 三问定案——基底选 uefi-sheng@4e782bdc（fork 增量约 120 行全在契约要害）、UniXNU 克隆 @fdf81eaa 可直接用（DarwinBoot 经 resolver 装配）、构建环境定 WSL2。下一步：WP1 骨架（在 src/uefi-x96maxplus 建 Amlogic 平台包 + 板包空构建）与 WP0.5 探针任务书，涉 lingling 安装与上机，逐项报批。
- 2026-11-29（续6）：WP1 骨架建成（老板批准 notes/09 清单后执行）：`src/uefi-x96maxplus/` 由 uefi-sheng@`4e782bdc` 整树复制分叉（HEAD 与子模块状态与源逐字一致，remote 改名 upstream-sheng）；新增 Silicon/Amlogic/Sm1Pkg（dsc.inc 引 SiliciumPkg 通用件 + GICv2 基址/定时器/核数 PCD、PlatformSecLib 空实现、PlatformPeiLib 桩）、Platforms/Amlogic/x96maxplusPkg（薄板 DSC/FDF、静态内存图 MemoryMapLib（地址全部出 notes/05/E0025）、DXE/APRIORI/RAW 装配、DeviceBuild.py）、Resources/Configs/x96maxplus.toml（FD 0x40000000/8 MiB、头 v0、页 4096、append_dtb=false），仓根 AGENTS.md/README.md 已换成本仓版本。静态自检全过：FV 引用的 26 个 INF 文件全部存在且全部在某 [Components] 中声明、toml 可解析、git 增量恰为新增三处 + 根文件两处。与 notes/09 的一处偏差：ConfigurationMapLib 未进板 DSC——该库类头文件只存在于 QcomPkg（高通遗产配置表），WP1 先不映射，若构建报缺再按报错补最小实现。下一步：WP1 构建任务书已成文（work/任务书-WP1构建-给本地Agent.md，含 WSL 补包清单与覆盖包 sha256），等老板批准 lingling 侧安装后下发；WP0.5 探针任务书待写。
- 2026-11-29（续7）：WP0.5 探针套件与任务书就绪：uxstub2（探针 B 桩扩展，入口快照 CurrentEL/SPSel 并打印）在本机以 ziglang 0.17.1 构建并全套主机侧校验通过（构建记录 work/probeWP05/BUILD.md；脚本数据段与探针 B 实证版逐字节一致）；套件 uxwp05-sdcard.zip 与任务书（work/任务书-WP05探针-入口EL测量-给本地Agent.md）待老板转发本地 agent 执行，结果回传后登记证据。WP1 构建任务书已由老板转发（2026-11-29 20:47），等本地 agent 回传日志判读验收门。
- 2026-11-29（续8）：WP1 首轮构建 FAILED 于 DeviceBuild.py --setup（本地 agent 执行报告，日志在 lingling D:\caogao\wp1-build\）：环境与树全部就位且优于预期（apt/pip 装齐，clang 18.1.3；lingling 侧子模块偏离实测 0；BootShim 以 toml 的 FD_BASE 0x40000000/FD_SIZE 0x800000 编译成功）。根因在 Muse：覆盖包里的 DeviceBuild.py 是凭通用模板印象写的，未照 WP0 已逐字读过的 sheng 原版——缺 __main__ 的 stuart 分派（-c SCRIPT_PATH + --setup/--update 分流）、缺 SettingsManager、缺 SetPlatformEnv 的 BLD_*_FD_BASE/FD_SIZE/FD_BLOCKS 注入，报错 "We weren't able to find PlatformBuild.py"。已更正：DeviceBuild.py 按 sheng 原版逐字改编重写（仅改名/路径 + 删 Binaries 必需子模块与 ACPI 厂商子路径两处既定偏差），语法校验过；新覆盖包 25,492 B、sha256 `85fdbc7d…0bfbe` 已送达 lingling 并核验。等本地 agent 重新覆盖后重跑构建判读。
- 2026-11-29（续9）：WP0.5 探针执行成功（E0030/F0021）：本地 agent 按任务书经 SD cfgload 链一次跑通，uxstub2 实测 **bootm 载荷入口为 EL2、SPSel=1（SP_EL2）**，CurrentEL 原始值 0x8，FDT 仍在 0x1ffe5000；拔卡后 LOS 正常启动（回滚验证）。串口日志已取回移植项目 logs/（11,735 B，md5 与 agent 报告一致）。含义：SEC 在本机走 EL2 分支（E0029 已实证该分支），WP2 以 EL2 为实测工况；notes/06 的 WP0.5 项与风险行同步关闭。当前在途：WP1 修复轮（新覆盖包已送达）等本地 agent 重跑构建。
- 2026-11-29（续10）：WP1 r2 构建再进一步（setup/update 成功、5 补丁应用、工具链过检）后 FAILED 于 PreBuild 的 DebugMacroCheck 插件：x96maxplusPkg 缺 .dec 文件，GetContainingPackage() 返回 None 后 Path(None) 抛 TypeError。根因仍在 Muse 的准备不足：shengPkg 里有 0 字节的 sheng.dec，WP0 研读时只读了"有内容"的文件、从未清点参考包的完整文件清单；且 notes/09 早已把".dec 是否需要"列为未定项，当时选了"等构建报错再补"，把 30 秒可查的事拖成一整轮构建。老板就此提出批评（准备不充分），成立。整改（本轮已执行）：①全量清点 shengPkg/KailuaPkg 文件清单与我方两包逐项对账——构建相关缺口仅 .dec 一处，已补 x96maxplus.dec（0 字节，同 sheng 做法）；②我方 DSC/inc 设置的 19 个 PCD 逐个在对应 .dec 中验存在，全过；③库类解析闭包预检并以 sheng 通用子集作对照——两边未解析集完全相同（6 个均为检查器对架构限定节的误报），我方无独有缺口，ConfigurationMapLib/AcpiTableUpdateLib 经闭包证实 WP1 模块集无人消费；④Resources/ramdisk 等打包输入在位。新覆盖包 v3（25,712 B，sha256 `1a3499bb…eb3ca`）已送达 lingling 核验，等 r3 重跑。
- 2026-11-29（续11）：**WP1 构建成功（Muse 本机验证）**。r3 失败（MemoryMapLib 用了外来类型 ARM_MEMORY_REGION_DESCRIPTOR_EX 与自创签名）后，老板指出本地 agent 每轮都要花钱、不能再拿它试错——流程就此改掉：Muse 在自己 VM 上搭起完整本地构建（LLVM 18.1.8 官方 tarball + 自下载 mu_nasm extdep 预置绕过 mono/NuGet + libtinfo5 兼容库；zig 的 clang 因系统寄存器名表不全弃用），全部迭代在本机完成。途中关掉的本地问题：stuart update 的 mono 依赖（按 edk2toolext 源码的 verify 规则预置真实 nupkg 内容+状态文件）、zig triple 拼写、llvm-lib/lld-link 缺失、zig 汇编器不认 EL2 系统寄存器名（换真 clang 解决）。最后的真问题：**fork 的 Sec.c 无条件直呼 BaseDebugLibSerialPortConstructor（第 184 行，fork 增量），而 SiliciumPkg.dsc.inc 仅在 TARGET=DEBUG 时把 DebugLib 映射到 BaseDebugLibSerialPort，RELEASE 映射的是 Null 版——故本平台必须以 DEBUG 构建**（也正合阶段 1 要 SEC 串口/屏幕输出的需求）。改 `-r DEBUG` 后一次通过：SILICIUM_UEFI.fd = 8,388,608 B（恰为声明的 8 MiB），BootShim 以 FD_BASE 0x40000000/FD_SIZE 0x800000 编译，打包产物 Mu-x96maxplus.img（284,672 B）一并生成。WP1 验收门（notes/09）四项全过。覆盖包 v4（25,663 B，sha256 `5d38efcf…21dafa`，含修正后的 MemoryMapLib.c）已送达 lingling；剩 lingling 确认构建一轮（命令加 `-r DEBUG`），预期一次成功。
- 2026-11-29（续12）：WP1 确认轮成功、**WP1 正式关闭**（E0031/F0022）：lingling 按覆盖包 v4 + `-r DEBUG` 一次构建成功（28 秒，46 镜像验证过），FD 8,388,608 B、Mu-x96maxplus.img 284,672 B，与 Muse 本机产物尺寸逐字节相同；两产物已取回 work/wp1-build/artifacts-lingling/ 且 md5 与 agent 报告一致（FD `63dce8df…`、img `b8b3ce9c…`）。下一步 WP2：MemoryMapLib 活 FDT 交集（X96maxplusPrepareMemoryMap 接入 PlatformSecLib 调用）+ meson UART SerialPortLib，照新规矩先本机出成果。
- 2026-11-29（续13）：**WP2 完成（host-verified）**：设计与对照清单 notes/10（准备阅读覆盖 sheng MemoryMapLib/PlatformSecLib/ShengBootMemoryDxe 全文、SiliciumPkg.dsc.inc 定时器与串口映射消费点、SerialPortLib.h 原型、notes/05/06 对照）。实现三件套：①板级 MemoryMapLib 的 `X96maxplusPrepareMemoryMap` 活 FDT 交集（照 sheng 算法，板级替换：DRAM 总量/银行健全性门、碎片回收加 [0,0xF5800000) 已证实包络、initrd+FDT 切除、异常回退静态表）；②新建板级 PlatformSecLib 并在板 DSC 覆盖 SoC 默认（调 Prepare，无 SMMU 动作——DT 无 SMMU 节点 E0025）；③新建 Sm1Pkg MesonUartSerialPortLib（基址 0xff803000 硬编码，TX 路径用探针已实证的 WFIFO/STATUS/TX_FULL bit21 口径）并在板 DSC 覆盖串口映射。本机 DEBUG 一次构建成功：FD 8,388,608 B、img 282,624 B；Sec.dll 链接清单实证四库均为新实例、FrameBufferSerialPortLib 零出现。领域 2（固件与启动）升至 host-verified（WP2 范围）。限制：串口 RX 未实现（状态位待取证）；initrd 缺失时 Prepare 回退静态表。下一步 WP3（DXE 最小集装配）；lingling 确认轮与 WP4 打包合并发出，探针 C 另行报批。
- 2026-11-29（续14）：**WP3 完成（host-verified，零文件改动）**：装配清单与逐项判定记 notes/11——我方 APRIORI/DXE/RAW 与 sheng 逐字对照，差集全部定性（DiskIo/Partition/English/Fat 与 UniXNURamDiskDxe/DarwinBoot → WP6；SimpleFb/GraphicsConsole → 阶段 3+；USB 三件无 HC 驱动可绑 → 后置；厂商件/BootGuard/BootMemoryDxe → 不加，各附理由）；命名范围以构建产物实证：ArmGicDxe（内含 GicV2/V3 双实现、运行时选版）、ArmTimerDxe（四中断 PCD 与 DT PPI 表逐一对应）、串口控制台链的 GUID 均在 FVMAIN 的 FFS 清单内，核心 26 件齐全。本机 DEBUG 重跑成功（FD 8,388,608 B、img 282,624 B）。下一步 WP4 打包（BootShim + uxboot.img/uxdtb.img/cfgload 套件，照探针 B 已实证格式），打包后合并发 lingling 确认轮；WP5 探针 C 另行报批。
- 2026-11-30（续15）：**WP4 完成（host-verified）**：镜像头审计记 notes/12——逐字段解析产物并与 losboot 对照，抓到并修正 toml 两处错误（kernel_addr 折算错误：WP1–WP3 实为 0x10080000；pagesize 为死键、产物实为 2048），连带摸清 base=0 被 build_uefi.py 跳过/溢出的机制坑；改后产物头字段与 losboot 逐一相同（kernel_addr 0x1080000 原地装载、页 2048）。BootShim.S 逐字复核：text_offset 槽位即 FD_BASE、image_size=FD_SIZE+shim、位置无关、不碰 x0。SD 套件组装于 work/probeC/（脚本/DTB 沿用已实证文件，uxboot 为新镜像 md5 `3bd217dd…`），verify_package.py 27 项全 PASS，套件 zip sha256 `082417e1…`。WP1–WP3 结论不受影响（仅未上机的镜像头字段）。下一步：lingling 确认轮（覆盖包 v5）+ 探针 C 任务书一并发老板批准。
- 2026-11-30（续16）：WP4 交付物已送达 lingling 并在 Windows 侧 SHA256 复核一致：覆盖包 v5（`D:\caogao\wp1-build\uefi-x96maxplus-overlay-v5.zip`，24 条目，sha256 `dd23b357…`）与探针 C 套件包（`D:\caogao\uxprobec\uxprobec-sdcard.zip`，sha256 `082417e1…`）。任务书 `work/任务书-确认构建与探针C-给本地Agent.md` 已备好（确认构建 + 探针 C 合并一轮；卡上 uxboot 用 Muse 已校验的构建以保持单一变量），待老板批准后转发本地 Agent 执行。
- 2026-11-30（续17）：老板已批准《任务书-确认构建与探针C》一轮执行（确认构建 + 探针 C 合并轮）。转发文本已交老板，由其转交本地 Agent；Muse 侧待回传后判读（构建日志、产物清点、串口日志、回滚验证）。
- 2026-11-30（续18）：**探针 C 第一轮执行完毕（E0032/F0023）**：确认构建在 lingling 一次复现（FD/img 尺寸逐字节一致）；上机链全通——bootm 解压 8.4 MB 级镜像并跳入（notes/04 §7 跨度项关闭）、SEC 横幅/MMU 25 区域/内存与平台 HOB/构造函数在真机全过（**WP2 内存图与第 1 层交接达成 device-verified**），止步于 `SEC: FV decompressed (Not Found)`。根因定案（notes/13）：我方 WP1 的 PlatformPeiLib 桩漏发 FV HOB，而 DecompressFirstFv 只搜 HOB 里的 FV——属 Muse 准备疏漏（替换树内默认件时未逐件核对其职责）。修复已实施并主机验证（PlatformPeiLib 改发 BuildFvHob，本机 DEBUG 构建成功、位码实见调用、尺寸不变）；第二轮套件（uxboot 新 md5 `b620a1cd…`，zip sha256 `3342b211…`）与覆盖包 v6（sha256 `33e5cd8d…`）已送达 lingling 并哈希复核，任务书 `work/任务书-探针C第二轮-给本地Agent.md` 待老板批准执行。拔卡回滚已验证（LOS 正常）。
- 2026-11-30（续19）：**探针 C 第二轮成功、阶段 1 完成（E0033/F0024）**：确认构建复现；上机 `SEC: FV decompressed (Success)` → DxeCore（0x6FD8E000）→ 24 个 DXE 驱动按序全加载零失败 → BDS 至 `[Bds] Unable to boot!` 设计终点。GCD 图实证 WP2 内存图的 initrd 逐页切除（0xD3E4B000 跨度）；BDS 失败后固件关机路径落入 BL30 suspend（非挂死，已记 E0033）。**area 2（Firmware and boot）升至 device-verified**；PLAN 阶段 1 已回填完成。下一步 WP6（阶段 2 入口）：UniXNURamDiskDxe + DiskIo/Partition/Fat 进 FD、/chosen 载荷打通、目标 unixnu.toml 可读；其设计与清单另行成文报老板。
- 2026-11-30（续20）：**WP6 主机侧完成（notes/14）**：UniXNU 应用 + UniXNUDxe + UniXNURamDiskDxe + DiskIo/Partition/Fat/English 装入 FD（DarwinBoot 不装——不在独立构建流 PackagesPath 内，留阶段 2 建仓时定，notes/14 §1.5）；4 MiB FAT16 载荷（\EFI\UniXNU\unixnu.toml，2 条目、默认 exit）自建并回读校验；本地 DEBUG 构建一次成功，FVMAIN 33 件 FFS、FD 仍 8,388,608 B。探针 D 套件 38/38 校验全过、已送 lingling 核对哈希；任务书待老板批准（探针 D = WP6 的真机验收：UNIXNURAMDISK 发布块设备 + `UNIXNU: config: loaded` 行）。
- 2026-11-30（续21）：老板批准探针 D 任务书，Muse 给出转发文本；执行结果待本地 agent 回报后登记（预期 E0034 起）。
- 2026-11-30（续22）：**探针 D 第一轮：前半链成功、BDS 断言停机，根因定死并修复（E0034/F0025）**。RamDiskDxe/FAT 真机验证（WP6 里程碑过半）；断言根因 = WP1 的 FDF 漏带 Extra.fdf.inc 中的 SetupBrowserDxe（FormBrowser2 缺失，EfiBootManagerBoot 的驱动健康检查路径断言）——同族准备疏漏第四次，教训与对照面修正记 notes/14 §8。修复（FDF 补一行）本地构建验证入 FV；第二轮套件 + 覆盖包 v8 已送 lingling，待老板批准执行。
- 2026-11-30（续23）：老板批准探针 D 第二轮（转发文本已在上一条给出）；tvOS IPSW 考察未点选，暂不启动。执行结果待本地 agent 回报后登记（预期 E0035 起）。
- 2026-11-30（续24）：**探针 D 第二轮：断言修复生效、应用被 BDS 加载并以设计内 Aborted 返回，但日志被平台掩码压制（E0035/F0026）**。根因 = UniXNU 日志级别 INFO 不在本平台 DebugPrintErrorLevel（0x8007EE0F）掩码内；修复 = DSC 把 PcdUniXNUDebugLevel 提到 0x80000000，构建报告已证入二进制。第三轮套件 + 覆盖包 v9 已送 lingling 核对，待老板批准（WP6 里程碑亲证轮）。
- 2026-11-30（续25）：老板批准探针 D 第三轮（转发文本已在上一条给出）；执行结果待本地 agent 回报后登记（预期 E0036 起，WP6 收尾轮）。
- 2026-11-30（续26）：探针 D 第三轮结果登记（E0036/F0027）：日志复活、应用全流程真机跑通（阶段 2 里程碑前半达成）；配置回落 built-in 的根因定死为我方手写 FAT 缺 LFN 条目（pyfatfs 独立复现），修复已双读者主机验证；第四轮套件（仅换 uxboot，固件不变）已备好送达。回滚采集按老板指示改为关键轮次才做。
- 2026-11-30（续27）：老板批准探针 D 第四轮（仅换卡上 uxboot、固件不变）；转发文本已于本日稍早给出。另：本日老板就历次失误质询，改进三条（独立神谕/机械清单/契约先行）已记入 AGENTS.md 与 work/执行前检查清单-防自证清单.md，第四轮套件即按新规矩验收（pyfatfs 独立复验 + LFN 列入检查项，40/40）。
- 2026-11-30（续28）：**WP6 完成、探针 D 收官（E0037/F0028）**：第四轮仅换卡上 uxboot（LFN 修复），真机打出 `config: loaded \EFI\UniXNU\unixnu.toml`、`2 entries`、菜单超时 3000 ms（我方配置值），整条载荷链（ramdisk→BlockIo→FAT→SFS→应用读配置）端到端真机贯通，阶段 2 前半达成；领域 2 表格等级同步为 device-verified。附带观察：本轮 BL30 的 DDR suspend 陷 `DMC_CHAN_STS` 循环（单次，相关性弱，观察项）。下一步：阶段 2 后半——DarwinBoot 集成与首个真实 kernelcache 载荷。
- 2026-11-30（续29）：IPSW 解剖完成（E0038/F0029，老板批准）：iPadOS 17.7.11（iPad7,1/j120ap）IPSW 下载并三重验证，profile fetch 四件形态实测成文 notes/15；定案 UniXNU 内核走自建路线、原厂 kernelcache 为供体——阶段 2 后半工作形态随之确定为 DarwinBoot 集成 + profile 流程复现。开放项：profile [payload] trust_cache_sha256 所指待 DarwinBoot 研读时定。
- 2026-11-30（续30）：DarwinBoot 研读与集成落地（E0039/F0030）：载荷契约全量定案（notes/16）——DarwinBoot.efi 走载荷 [[driver]]、xnu 条目禁 dtb、内核须裸 Mach-O、设备树为 ADT、trustcache 为容器格式；IPSW 两份 trustcache 载荷拼成的容器 sha256 命中 profile [payload] 钉子（7416ca4f…），notes/15 开放项关闭一半；我方构建已产出 DarwinBoot.efi（36,864 B，本地验证）。下一步：探针 E 套件（LZFSE 解包 + 最小 ADT + Payloads 布局）。
- 2026-11-30（续31）：探针 E 套件本地备齐（E0040/F0031）：LZFSE 解包出裸 Mach-O（切片 sha256 命中 profile [kernel] 钉子，notes/15 §4 口径已更正）、最小 ADT（216 B，仅 TrustCache 槽）、Payloads 布局 64 MiB 载荷、verify 52/52（pyfatfs 独立读回 + 三份 DarwinBoot 契约转录）。任务书已出，待老板批准上机（里程碑 4）。
- 2026-11-30（续32）：探针 E 第一轮上机（E0041/F0032）：未进固件——67 MB 镜像末端跨 secmon 区（0x05000000）触发 U-Boot android_image_need_move 的整图 malloc 失败，两次复现；链回落 LineageOS 正常（回滚由回落本身证明）。修复方向定案：载荷 64→52 MiB，整图末端回到已证明几何类别；第二轮套件本地备齐后待批。
- 2026-11-30（续33）：探针 E 第二轮（E0042/F0033）：第 1 层几何修复成功（need_move 消失、52 MiB 载荷落点正常），UniXNU 侧全通至 xnu 交接，但 DarwinBoot 返回 Unsupported 且全程沉默——根因定案为异常级别（固件全程 EL2，DarwinBoot 要求 EL1；其 Print 输出只达帧缓冲故串口不可见）。修复=DarwinBoot 本地分叉三补丁（EL 门槛放行 EL2、DarwinEnter 交接点 eret 降 EL1、Print 镜像串口），已实现并本地构建中；toml 的 action 条目 type 漏写一并修正。
- 2026-11-30（续34）：阶段 3 定界完成（E0043/F0034，notes/17）：上游模型=DTS→ADT 生成 + XnuPrelink 预链接内核 + ArmDTPlatform/ArmCpu 平台组件；ADT 硬契约全量摘清（NVRAM proxy/cpus/psci/arm-io 窗口/缺槽即 EFI_COMPROMISED_DATA）；三个硬问题定位（预链接构建体系、GICv2 缺口、Meson UART 控制台）；WP7–WP12 草案待里程碑 4 后确认。
- 2026-11-30（续35）：探针 E 第三轮成功——**里程碑 4 达成，阶段 2 收官**（E0044/F0035，notes/18）：六条判据全中，DarwinBoot 交接摘要与本地预测逐项一致。交接后异常定性：ESR EC 0x0E Illegal Execution state、保存 SPSR 呈 EL2h+IL，主假设 eret 目标状态被判非法（子因待判别），判别仪表与探针 F 并入下一批同轮多测。附带定案固件无 GOP，WP11（XNU 控制台）权重上调。
- 2026-11-30（续36）：WP7/WP8 主机侧完成（E0045/F0036，notes/19）：SM1 DTS（dtc 编译+回读）与完整 ADT（12,908 B，三路校验 24/24）就绪；探针 F 批次套件组装完成（仪表版 DarwinBoot + 两份 ADT，两变体 verify 55/55），待上机两启。
- 2026-11-30（续37）：探针 F 批次两启完成（E0046/F0037）：eret 异常定案——固件 HCR_EL2=0x8800003A 的 TGE=1 使 eret 到 EL1 本身非法（DBEL1 两启未触发，EL1 从未开始执行）；完整 ADT 被 DarwinBoot 设备侧接受（六判据再全中、零 ADT 报错），WP8 的 DarwinBoot 层契约设备验证完成。修复已本地实现：DarwinEnter 在 eret 前将 HCR_EL2 置为中性值（仅 RW），探针 G 待上机。卡上 E3 镜像损坏事件已记录（agent 删坏重写+双回读，卷恢复 Healthy）。
- 2026-11-30（续38）：探针 G 成功（E0047/F0038）：HCR 修复设备验证通过——六判据再全中，DBE2 读回 HCR=0x80000002（关键位全清、RW=1；bit1 SWIO 来源未定、惰性），F 轮的 Illegal Execution state 异常消失，eret 落入 EL1 成立。库存切片探针线收官；下一步 WP9 预链接内核（先读 building.md 与 profile [kernel] 全表，列构建输入清单请老板定构建主机）。TF 卡连续两轮异常信号，建议换新卡。
- 2026-11-30（续39）：WP9 构建输入清单完成（notes/21），老板选定 C 分工（DECISIONS 2026-11-30 第二条）：摸索在 Muse VM（工作副本）、全量编译在 lingling WSL。下一步：读 requirements/build-kernel 与 examples/device，建工作副本与 x96maxplus 设备仓库 v1，跑通 defconfig/status。
- 2026-11-30（续40）：WP9 摸索第一轮完成（notes/22）：UniXNU 工作副本就绪（只读克隆未动）；设备仓库 src/UniXNU-x96maxplus 与 SoC 仓库 src/UniXNU-s905x3-common v1 建成；defconfig/status 全绿（四层 profile、六组件、补丁序、refer 钉死清单全部解析）。发现：NATIVE_RAM_BLOCK 标志无人置位（v2 defconfig 补）；SoC 本地源未入 lock（仓库 git 化后消除）。fetch 已后台启动，完成后跑 tree。
- 2026-11-30（续41）：fetch（11 分钟，out/ 696 MB，unixnu.lock 已写入设备仓库）与 tree（14 秒组装完成）均成功——C 分工摸索主线 defconfig→fetch→tree 全通（notes/22 §4）。剩余前置：工具链安装（lingling 阶段）、defconfig v2 补 NATIVE_RAM_BLOCK、WP10 GICv2 方案。
- 2026-11-30（续42）：WP10 判读完成（notes/23）：ArmCpu 全文 1,443 行证实 GICv3 假设深入每一层（mapGic 硬验 compatible="arm,gic-v3"+PIDR2 版本 3、ICC_* 系统寄存器贯穿中断/IPI/SPI）；skipGic 只是诊断（定时器关），不能作运行配置。路线定案：分叉 ArmCpu、在 compatible 分派点加 GICv2 后端（改动面约 1/3 文件），PSCI/定时器/SMP 机制原样复用；ADT 契约核对通过（cpu reg 已压成 u32、/psci smc、/arm-io/intc 命名）。defconfig v2 已改并经解析器复验（NATIVE_RAM_BLOCK 入合并配置、ARMCPU 保留）。关键并行性：GICv2 缺口是运行时问题不是编译问题——lingling 的工具链+首轮 build kernel 可与本地 GICv2 后端编写并行推进。
- 2026-11-30（续43）：WP9 lingling 阶段包已交付并远端验哈希：`D:\caogao\wp9\` 内任务书（taskbook-wp9.md，4,377 B）、wp9-repos-20261130.tar.gz（sha256 56f0c50e…，设备+SoC 两仓库含 unixnu.lock）、kernel.macho（46,415,900 B，sha256 25d98364…，原厂 kernelcache 的 LZFSE 解压件，供 --kernelcache 免下 6.8 GB IPSW）。任务书内容：WSL 内摆三仓库（同级、ext4）→ tmux 装 Linux 工具链 → defconfig/fetch/tree 复现 → tmux 首轮 build kernel，失败只回传日志不自行改源。WP11 定界完成（notes/24）：控制台归 SoC kit 平台件，我方需 Meson UART 平台件；无帧缓冲后备，串口是里程碑 5 唯一调试通道。下一步本地主线：ArmCpu 的 GICv2 后端分叉（SoC kit 承载方式随 WP11 的 kit 接法一并定）。
- 2026-11-30（续44）：WP9 lingling 首轮结果：工具链装好（45 分钟，--check rc=0），defconfig/fetch/tree/status 在 lingling 全绿（两地一致实证）；build kernel 秒退于 `[kernel] archives needs component entries for: RamBlock`。根因（notes/25，本地用项目自带 archive_plan 逐字复现）：archives 单在 arch 层（8 条，不含 RamBlock），board 侧是 replace-not-append，设备选入单外组件必须整表重列+追加——上游 enchilada 记录有同一失败的先例与修法。已修复设备仓库 board.toml（9 条，RamBlock 末位），本地 harness 验证 PLAN OK。修正版 board.toml 待推送 lingling 后由 agent 替换并重跑 build kernel。附带更正：任务书中 status 应排在 fetch 之后（本轮我的排序错误，agent 处理正确）。
- 2026-11-30（续45）：WP9 第二轮：RamBlock 门已过；build kernel 退在 OS 层 zzz-boot-progress.patch——其 bsd_init.c hunk 的上下文依赖 sheng-platform-power.patch 引入的 PMGR 调用块，而我方 soc series 还是空占位（notes/25 第二轮补记）。生态惯例是平台层自带该补丁作前置上下文；XNU_SHENG_PMGR 默认 0、我方不开，块编译期消失，链接安全。已给 SoC 仓库补入逐字节一致的该补丁并写入 soc series；本地用项目自带 plan() + 对钉版 xnu 源码真实 git apply 干跑验证 60/60 全过。待推送 lingling 跑第三轮。
- 2026-11-30（续46）：WP9 第三轮：补丁链 60/60 全过、归档全建，卡在最终 XNU 链接 20 个未定义符号（E0048/F0039，详判 notes/25 第三轮节）。处置：(1) RamBlock 撤出里程碑 5 构建（组件/archives/defconfig 三处；其存储 ABI 绑定资格化——审计需真机 GDB 观测、本钉版无记录版 bindings——归 WP12）；(2) SoC 新增 sm1-platform-sleep-hook.patch，在 osfmk/arm64/cpu.c 定义 arm64_platform_sleep_hook（ArmCpu 契约指定的 board patch 职责）。本地预演全过：archive_plan 8 条、config 无 RAM_BLOCK、patches.plan 61 条、preflight OK、git apply 干跑 61/61。第四轮文件待推送 lingling。
- 2026-11-30（续47）：WP9 第四轮：四件到位、defconfig/tree rc=0，build kernel 93 秒——补丁 61/61、归档全成、**XNU 链接通过，原生内核 mach.development.bcm2837.unstripped.noctf（18,196,048 B）产出**（E0049/F0040）；prelink 被 kernelcache 哈希门拦下：第一轮交付的 --kernelcache 是 fat 容器（25d98364…）而非契约要求的裸切片（钉值 f18b4df8…）——Muse 交付选文件错误。本地已逐字节证明容器内切片即钉值文件；第五轮 agent 本地切片+验哈希后重跑，免重传。
- 2026-11-30（续48）：WP9 第五轮成功——**预链接内核产出**（E0050/F0041）：切片 sha256 对钉值，prelink 首次实跑通过，kernel.macho 51,040,256 B（sha256 6866163e…）+ kernel.json；prelink.log 自述 runtime unqualified。里程碑 5 构建半边达成，WP9 收官。下一步：内核拉回 Muse 侧验哈希，组装探针 H 载荷；WP10/WP11 并行推进设备侧可见性。
- 2026-11-30（续49）：tvOS 17.6.1 解剖完成（E0051/F0042，notes/26）：AppleTV5,3 IPSW 下载验真存档（work/ipsw-tvos/）；内核 xnu-10063.143.1 与在用钉版同代；形态差异（LZSS 裸 Mach-O、无 Cryptex、roots 31 条缺 2）全测。DECISIONS.md 第三条已落：最终目标定版 tvOS 17.6.1，供体策略与功能边界入档。两处 Muse 任务书错误（cpid 0x8003→实测 t7000/0x7000；roots 34→实测 31）由解剖方抓出并已更正。
- 2026-11-30（续50）：WP10 托管定案并落地（notes/27）：分叉目录 src/ArmCpu-x96maxplus/（与只读克隆 diff -r 全等），设备仓库 local.toml 以 [[source]] 覆盖 driver:ArmCpu（building.md 优先级 4 的落盘机制，避开 alioth 命令行覆盖不入仓的缺陷）；本地 status 实证 `driver ArmCpu local (feeds)`。探针 H 改为两启批次（基线内核 + GICv2 内核）。GICv2 后端编码待续（清单 notes/23 §4）。
- 2026-11-30（续51）：WP10 GICv2 后端已实现（领域 3 → implemented）：src/ArmCpu-x96maxplus/ArmCpu.cpp 相对钉版 22 hunk（mapGic compatible 分发 + v2 门、initDistributorV2、initCpuInterface、GICC_IAR/EOIR、GICD_SGIR、ITARGETSR、gicGroup1 睡眠/静默分发；v3 路径除分发点外逐字未动，diff 已核），分叉说明 FORK.md 同步落盘；诊断入口三件（gic_diag/sgi_selfprobe/ipi_selftest）保持 v3 实现（已 grep 组装树确认无树内调用者，本板禁用已注明）。主机侧检查：组件自带 check-mmio-access.py PASS（xcrun shim + 本地 LLVM 18）；unixnu tree 实证 drivers/ArmCpu 链接到分叉。配套改动：sm1.dtsi 的 GICC reg 窗口 0x100→0x2000（notes/23 §4 要求，覆盖 GICC_DIR）；DTB/ADT 重生成待本机 dtc 恢复（运行时部署冲掉，重装中），完成后须更新探针 H 校验的 ADT 钉值。全量编译 = lingling 第六轮 build kernel（local.toml 自动生效）；真机验证 = 探针 H 第二启。
- 2026-11-30（续52）：WP11 控制台路线读源后改判并实现（notes/28，取代 notes/24 的 kit 假设）：xnu 的 pexpert 串口后端表才是正解——我方 BCM2837 配置只开 PI3_UART 且 ADT 无 gpio/aux 节点，故现状零后端注册（交接后静默的内核侧原因）。SoC 补丁 sm1-meson-uart-console.patch 已落地（series 第三条，sha256 1f9802ee…）：protos.h 加 SERIAL_MESON_UART=0x20；pe_serial.c 加 Meson 后端（WFIFO 32 位写 + STATUS bit21 轮询，与固件串口库同构；init 空转保住固件 115200 配置；RX 恒无输入，has_irq 不设）+ serial_init 注册块（仿 VMAPPLE 分支；我方 ADT uart0 的 reg 已实测为相对偏移 0x803000/0x18，契约吻合）。主机验证：patches.plan 62 条、preflight OK、钉版 xnu scratch 克隆 62/62 全序干跑通过。全量编译同第六轮；真机看探针 H 第二启。
- 2026-11-30（续53）：探针 H 第一启套件就绪 + 第六轮已交付（E0052/F0043，notes/29）：预链接内核回拉验哈希（两度被打断后完成）；本机双路解析证 DarwinBoot 契约全合（MH_EXECUTE、LC_UNIXTHREAD 入口 0xfffffff007414488、基址 0xfffffff00427c000、跨度 64.2 MiB、kernel.json 的 original/slide/roots 全对上，abi_qualified=False 为已知未资格状态）。新 ADT（GICC 0x2000）8fc1ac98… 已重生成（dtc 恢复后），verify_adt 24/24。第一启 uxboot.img（md5 df2432e0…）校验 56/56。第六轮包已 SCP 至 lingling D:\caogao\wp9\ 并远端验哈希：wp9-round6-repos.tar.gz（aa4f6b25…，设备+SoC+ArmCpu 分叉三仓）+ taskbook-wp9-round6.md（1a3eaca7…）。等 agent 构建出 kernel2 后回拉组装第二启，两启同批上机。
- 2026-11-30（续54）：第六轮成功、两启批次已交付（E0053/F0044）：裸命令 build kernel rc=0，ArmCpu 分叉 + Meson 控制台补丁编入并 prelink，原生内核 +1,464 B；`no IPSW` 预判被实测推翻（合并 board 机制，任务书与记忆已更正留痕）。kernel2（a17f9976…）回拉验哈希 + 双路解析：布局与 kernel1 全同，两启判据同值。第二启套件 56/56（uxboot2 md5 561ae921…）；批次 zip（34ff7569…）+ 任务书（07d88337…）已 SCP 至 D:\caogao\uxprobeh\ 并远端验哈希。下一步：agent 会同老板执行两启上机（写卡回读 md5 门、无回滚采集），日志回来后登记里程碑 5 判读。
- 2026-11-30（续55）：**探针 H 两启完成——里程碑 5 达成**（E0054/F0045，notes/30）：第一启 DarwinBoot 接受预链接内核并交接（va=0xFFFFFFF00427C000、入口偏移 0x3198488 精确相符）；第二启内核真机执行，VM/PE 初始化完成、进 IOKit 平台初始化后 panic 并经串口完整打出——**WP11 Meson 控制台真机验证成立（area 14 诊断通道外，内核控制台自此可用）**。panic 已符号化 + 源码定位：IODeviceTreeAlloc 的 AddPHandle 要求 intc 具备 `AAPL,phandle`，我方 ADT 只有 Linux 式 `phandle` → 中断父级查无 → NULL 解引用。新开 **WP13**：先用上游真实 generate() 对 sm8550 与我方 DTB 做产出对照（解释上游为何不产出该属性却能过点），再定生成器修法。WP10 状态：cpu 0 已跑到 IOKit 平台初始化；GICv2 中断投递端到端验证顺延到 WP13 修复后的下一启。阶段 3 继续推进（目标 userspace）。
- 2026-11-30（续56）：**WP13 查明并修复**（E0055/F0046，notes/31）：上游真实 generate() 对照证明 make_adt.py 忠实（仅差一项板级覆盖）；上游不过点的原因是其带中断节点全部 disabled、从不导出——缺口潜伏而非被满足。修法落在生成器层派生 AAPL,phandle（新 ADT 6d6455a3…，verify 25/25）。探针 I 套件就绪（56/56，与 H 第二启同内核仅换 ADT，uxboot md5 656b98e6…）。交付遇 Tailscale 吞吐塌方（约 4 KB/s、三次断管），改走 Muse 存储链接交付 zip（agent 下载后验 sha256 7e6a3349…），任务书已 SCP 送达并验哈希。待老板/agent 执行探针 I 单启。
- 2026-11-30（续57）：**探针 I 完成——WP13 真机验证成立**（E0056/F0047，notes/33）：旧 panic 签名全文计数全 0，内核越过 IODeviceTreeAlloc；DBE2 后仍静默，问题收敛为控制台选择。**探针 J 已备并交付**：单变量加 `serial=3`（其余与 I 逐字节相同），uxboot md5 7d0ff3fb…，verify 56/56，zip 走存储链接（sha256 5e4012c7…），任务书已验哈希送达。待上机。
- 2026-11-30（续58）：**探针 J 完成——阶段 5 收官**（E0057/F0048，notes/34）：serial=3 后完整启动日志流出，WP11 完全闭环（area 14 维持 device-verified）；日志内中断控制器注册 + 线程调度证据使 **WP10 获日志级真机验证，area 3（CPU 与中断）升 device-verified**（证据强度为日志级，非计数器判读）。NVRAM proxy 与 trust cache 均被内核正确消费。终局停在等根设备（IOMedia/Apple_HFS），**WP12 开题**（notes/34 §2）。卡异常第三轮出现，WP12 前建议换新 TF 卡。
- 2026-11-30（续59）：**WP12 开题完成**（notes/35）：存储契约全链读通——toml `initrd` 字段→loader 协议→DarwinBoot 填 RAMDisk/PackedRAMDisk 占位→NativeRamBlock（personality 由 core 补丁 XNU_NATIVE_RAM_BLOCK 门控）→IOStorageFamily 分区/IOMedia→根匹配（/chosen/root-matching 仅当 board 设 root_match_volume_uuid；profile os_volume_uuid 04769D26…）。绑定路线定为**自产**：上游 HEAD 查无存储 recorded bindings 主仓记录件，audit 静态内容可从 kernel2 候选机械提取并与切片互验（live 一项以静态全验替代、明示记录）。分阶：WP12a 绑定自产+链接验证 → WP12b 最小 HFS 桩盘打通链路 → WP12c 真 APFS 根卷（承载问题独立课题）。area 5（Storage and root）维持 planned，WP12a 启动即升 implemented。
- 2026-11-30（续60）：**WP12a 本地部分完成**（notes/36）：审计自产成功——vtable 定位经三项内在资格化，四个特殊值与生态 recorded 值逐项相等，176/14 计数与审计要求精确吻合，14 未绑定槽与切片互验通过；area 5 升 implemented。残差明示：live metaclass 布局未验（运行时构造，补偿证据为探针 J 真机启动）；14 个 reference_name 待参考编译补齐（本机卡在 MIG 生成头，列为第七轮预期停点）。配置已落地并本机过门（board archives 10 项、defconfig v4、preflight OK）；第七轮包（972cf9c7…）+ 审计（170ceb5d…）+ 任务书（90f0dc27…）已 SCP 送达 D:\caogao\wp9\ 并远端验哈希。待老板转发执行。
- 2026-11-30（续61）：**WP12b 本地备齐**（notes/37）：ADT 生成器加 data 选项、新增 RAMDisk 占位（新 ADT 82eb7743…，verify 25/25）；桩盘建成并经 sgdisk/fsck 双验（GPT + AF00 分区 + HFS+ StubRoot，3490bc7d…）；探针 K 干装（kernel2 占位）verify 57/57，载荷卷扩至 60 MiB、几何余量 2.1 MB，toml 已带 initrd。只差 kernel3 换装复验即可上机（另需新 TF 卡）。
- 2026-11-30（续62）：**WP9 第七轮按预期停在 archive-10**（notes/36 §4）：前置全绿、RamBlock 组件建成，bindings 脚本因 14 个 null 名崩溃——与任务书预告一致，agent 停步未改文件。第七轮 b 已交付：补名脚本 fill_audit_names.py（10ecc416…，照审计原法编译参考对象、176 名逐槽互验后填 14 名）+ 任务书（3c538853…）送达 D:\caogao\wp9\ 并验哈希，待执行后增量重跑 build kernel 出 kernel3。
- 2026-11-30（续63）：**第七轮 b 停在参考编译**（notes/36 §4）：11 条错误全为 designated-initializer 告警——根因是 Muse 的脚本没带 kernel.py linux_env 为编译记录重放者准备的 CCC_OVERRIDE_OPTIONS（agent 只读观察命中）。第七轮 c 已交付：脚本 v2（a7d8ad36…）补入该环境变量 + 任务书（91f2aed9…），送达验哈希，待执行。
- 2026-11-30（续64）：**第七轮 c：补名全胜、bindings 通过，链接剩 8 个弱符号**（notes/36 §4）：参考对象逐槽印证我方 176 名全等（审计派生获独立实现确认），archive-10 PASS 并生成 bindings.json；未定义符号 20→8，全是设计上可缺省的 weak_import 后端组。第七轮 d 已交付：SoC 新增拒绝型桩补丁（mode=0 与后端缺失等价，9ef06f17…）+ series（e3487e04…）+ 任务书（35f0e511…），本机干跑 63/63，待执行出 kernel3——WP12a 最后一关。
- 2026-11-30（续65）：**第七轮 d 成功——WP12a 完成**（E0058/F0049）：63 补丁全过、XNU 链接通过、prelink 完成，**kernel3 产出并归档（51,109,888 B，sha256 5d12269f…）**。area 5（Storage and root）升 host-verified（构建侧闭环；真机行为待探针 K）。kernel3 拉回本机验哈希后即换装探针 K 套件（干装脚本已改 pin）。
- 2026-12-01（续66）：**探针 K 套件就绪**（E0059/F0050，notes/38）：kernel3 经 Drive 中转回收并验哈希；extents 与 kernel2 逐条全等（绑定原样适用）；entry offset 新值 0x31A0488。套件 verify **57/57**，zip 795af884… 经存储链接交付、任务书 117bc2b3… 已送达远端验哈希。待老板转发任务书 + 新 TF 卡即可上机（单次上电，判据阶梯与结局 a–e 已预登记于任务书）。
- 2026-12-01（续67）：**探针 K 结局 (e)——bootm 尺寸上限漏检；K2 修正套件就绪**（E0060/F0051，notes/39）：K 的 63.3 MB 镜像在 U-Boot `android_image_need_move` malloc 失败（两次逐字复现），存储链未上机、kernel3 未运行。三点定标：≤54,908,928 B 已证可启动、≥63,297,536 B 必失败。K2 只改尺寸：桩盘 2.5 MiB、载荷回 52 MiB、整图恰 54,908,928 B，verify 新增尺寸上限永久检查后 58/58；zip 7187e850… + 任务书 5d298267… 已交付。area 5 维持 host-verified（真机验证顺延 K2）。
- 2026-12-01（续68）：**探针 K2 结局 (b)——kernel3 真机首跑成功，WP12b 停在 NativeRamBlock 无痕**（E0061/F0052，notes/40）：bootm 通过、DarwinBoot 契约双中、XNU 零 panic 到 root 等待；md0 经源码定案为 BSD memdev（槽数据入核的旁证）。排除：个性未入核、槽不可读、双槽拒斥、存储栈缺失。故障域收敛为"未实例化 / start 静默拒斥 / 注册后下游"三段。**插桩已备**：RamBlock 本地分叉（src/RamBlock-x96maxplus，NRB-DIAG 编号日志，diff 核验仅诊断差异）+ local.toml 覆盖 + WP9 第八轮任务书（939fe86c…）与仓库包（668ffcb9…）已送 D:\caogao\wp9\ 远端验哈希；出 kernel4 后探针 K3 一启定位。
- 2026-12-01（续69）：**WP9 第八轮完成 + 探针 K3 套件就绪**：第八轮四步 rc=0，status 实证 `RamBlock local (feeds)`、补丁 63、strings 自检 NRB-DIAG 13 条入核；kernel4（51,109,888 B，sha256 7e1483d9…）回收双路核验——与 kernel3 同尺寸、LC_UNIXTHREAD pc 同值（入口偏移仍 0x31A0488）、json 的 original/slide/roots/components/extents 逐项相同，确为纯诊断差分。K3 套件组装毕（work/probeK3/）：载荷仅内核换代（ADT/信任缓存/桩盘/toml 与 K2 同），uxboot 54,908,928 B md5 50df92e2…，verify 58/58；zip 0befe318… 链接交付（至 2026-12-03 15:20 CST），任务书 0aa7641d… 已送 D:\caogao\uxprobek\ 远端验哈希。待老板转发后单启定位 NRB-DIAG 分支。另 notes/41（网页/文档复读）：alioth 记录证 RamBlock-IOMedia 为生态实测正道；asteroids 同形死锁先例经查与我们的构建无对应机制（低先验保留）。
- 2026-12-01（续70）：**探针 K3 定位成功——RamBlock 全程无罪，故障收敛至读结果/字节同一性**（E0062/F0053，notes/42）：NRB-DIAG 9 行全中无失败分支，start/注册/虚表按 recordMediaParameters 序到齐、LBA0 读已发；notes/36 metaclass 挂账销账。本地复核：桩盘 GPT 独立解析全验、IOStorageFamily 扫描全门逐项代入通过——纸面应通。**插桩 v2 已备**：分叉加 start 内种子全量 FNV-1a-64（文件期望 0x5c90d632a50a633d）+ doAsyncReadWrite 全调用/完成状态日志；WP9 第九轮任务书（c90a1666…）+ 仓库包（40463338…）已送 D:\caogao\wp9\ 远端验哈希，出 kernel5 后探针 K4 定案。

## 续71（2026-12-01）：第九轮 kernel5 回收双路核验 + 探针 K4 套件就绪

- **第九轮回收核验（Muse 侧独立）**：kernel5-prelinked.macho sha256 d3f3840b…ce8、json sha256 992be36d…e17，与 agent 报告逐字一致；LC_UNIXTHREAD pc 0xfffffff00741c488 == kernel4；json 的 original/slide/roots/components/extents 与 kernel4 **全部相等**——kernel5 相对 kernel4 为纯插桩 v2 差异（与 kernel3 同布局）；核内 NRB-DIAG 字符串 15 条、fnv 行在位。
- **K4 套件就绪**（work/probeK4/）：K3 配方仅换 kernel5；组包中途首版误用 216 B 旧边车 ADT（漏 `--adt-file`），校验抓出 2 项失败后重打——ADT 13,000 B sha256 82eb7743…919；uxboot.img 54,908,928 B md5 231c00b0…，verify 58/58；zip sha256 0366982b…，存储链接至 2026-12-03 15:47 CST。K4 任务书 sha256 8156ec47… 已交付 D:\caogao\uxprobek\ 并远端验哈希一致。
- **下一步**：老板转发 K4 任务书；K4 按 notes/42 §4 判读表裁定种子字节身份与读序列。

## 续72（2026-12-01）：补读分析——WP12b 两处契约缺陷（E0063/F0054，notes/43）

- **个性面正式排除**：kernel5 与原厂 slice 的 IOGUIDPartitionScheme/IOBlockStorageDriver 个性语义逐项相同（此前未做成的对照已补完）。
- **缺陷一（匹配）**：GPT 分区 media 的 Content=类型 GUID 文本，永匹配不上 fallback 根等待 {IOMedia, Content=Apple_HFS}（IOKitBSDInit 无 rd/boot-uuid 时）；notes/42 原"必然产出 Apple_HFS 分区 media"已更正。
- **缺陷二（挂载）**：board.toml [kernel.prelink] roots 无 com.apple.filesystems.hfs，kernel5 内无 HFS 代码（串检全 0；原厂 slice 有）。
- **预案已备**：桩盘 v3（MBR 0xAF + 原 HFS+ 卷，sha256 34f6360c…，独立解析通过，work/probeK5/inputs/）；round 10 = roots 加 hfs 一行出 kernel6（串检门 hfs_mount>0）；探针 K5 一启验匹配+挂载。K4 照跑但上限为链证明。

## 续73（2026-12-01）：round 10 备料——board.toml roots 加 HFS（F0054 修复一）

- **改动**：`src/UniXNU-x96maxplus/board.toml` [kernel.prelink] roots 加 `com.apple.filesystems.hfs.kext`（插于 apfs 之后，共 31 根）。根名形式已核：donor slice 预链接信息中该 kext 的 CFBundleIdentifier 原文即带 `.kext` 后缀（apfs 的 id 无后缀、与现行可用根名一致，证 roots 按 CFBundleIdentifier 精确匹配；XnuPrelink dependency_closure 对未知根名抛 `Missing prelink dependency` 硬失败，不会静默跳过）。
- **交付**：wp9-round10-repos.tar.gz sha256 97e71023…（设备仓库 + RamBlock v2，后者与第九轮逐字节相同）+ taskbook-wp9-round10.md sha256 294d7d38…，均已 SCP 至 D:\caogao\wp9\ 并远端验哈希一致。书内验收门：hfs_mount 串检 ≥1、NRB-DIAG 仍 15、kernel6 确切字节数必报（载荷装配尺寸核算在 Muse 侧）。
- **状态**：备料就绪，待 K4 回收后由老板转发（构建与 K4 上机互不干扰，顺序由老板定）。桩盘 v3 已备（续72）。完成度：implemented（本地）→ 待 host-verified（round 10 构建）。

## 续74（2026-12-01）：探针 K4 判读（E0064/F0055，notes/44）+ K4 任务书表格更正

- **K4 落点 B**：seed FNV 逐位命中（DarwinBoot 拷贝字节精确）；7 次读全 status=0、actual 精确，scan 读序（LBA0/1/2×32）完整执行——WP12b 存储链全线贯通证实，notes/42 两个未决量双双关闭（均为无故障）。终局 Waiting 由 F0054 两缺陷完整解释。下一步：round 10 转发 → kernel6 + 桩盘 v3 → 探针 K5。
- **更正**：K4 任务书文件表为 Muse 凭记忆手写之误（cfgload/uxcfg2 标 2,093 B、uxdtb.img 标 27,648 B，md5 全串皆误；真值 cfgload 286 B/55eac14fb928…、uxcfg2 351 B/8934170de2d4…、uxdtb.img 94,504 B/b3d56cc0c960…，本地文件/zip/agent 实测/agent sha256 四方一致）。K3 书与 probeWP05/BUILD.md 的值原本正确，本轮未抄未测。zip sha 与 uxboot 行出自组包实测故无误，agent 据此判定，K3/K4 结论不受影响。新规矩（入防自证清单）：任务书文件表由脚本从实物机械生成。

## 续75（2026-12-01）：kernel6 回收核验 + 探针 K5 套件就绪

- **kernel6 双路核验（Muse 侧独立）**：macho sha256 5bdfafda…48b6、json 3dbc18e5…aa 与第十轮报告一致；51,118,080 B（+8,192 vs kernel5）；入口 pc 0xfffffff00741c488 不变；original/slide 与 kernel5 相同，extents 因新增 kext 位移（预期）；components 30→31，恰加 com.apple.filesystems.hfs.kext、无删减；hfs_mount 本地串检 50 次（与原厂 slice 同数；agent 报 49 为计数口径差，不影响验收门 ≥1）；NRB-DIAG 15 条 + fnv 行在位。
- **K5 套件就绪**（work/probeK5/）：kernel6 + 桩盘 v3（MBR 0xAF，data.img sha256 34f6360c…）；组包一次成功（ADT 13,000 B 正确边车）；uxboot 54,908,928 B md5 0253dcb5…（尺寸级不变，载荷簇 13,154/13,294）；verify 58/58；zip sha256 001ec747…，链接至 2026-12-03 16:58 CST。桩 v3 参考 FNV=0x296ad730eb737a74、hdr512 应全零（无 GPT），已写入书内预期。K5 任务书文件表由脚本从实物机械生成（新规矩首轮执行）；书 sha256 以交付验哈希为准，SCP 至 D:\caogao\uxprobek\。
- **下一步**：老板转发 K5 任务书；K5 三结局判读表在书 §0（A=WP12b 闭环，B=桩卷可挂载性，C=再判）。

## 续76（2026-12-01）：探针 K5 结局 A——WP12b 关闭（E0065/F0056，notes/45）

- **K5 一次通过**：桩 v3 FNV 逐位命中；Waiting 后即 Got boot device（注册表全路径 IOResources→NativeRamBlock→IOBlockStorageDriver→IOFDiskPartitionScheme/Untitled 1@1）、BSD root: disk0s1；panic 于挂载后 rootvp 认证（预期终点）。F0054 修复对一次解除三轮根等待；桩卷可挂载性销账（hfs.kext 接受自制最小 HFS+ 卷）。
- **hfs_mount 49/50 结案**：计数口径差——strings 法 kernel6 与原厂 slice 同为 49，字节法同为 50。
- **卡**：第二次故障（Full Repair Needed → 全格式化重写成功）。WP12c 起换新卡（设计输入）。
- **下一闸口 WP12c**：真实 APFS 根递送（5.1 GB 传输）+ root_match_volume_uuid + 根认证（bsd_init rootvp 一线）。

## 续77（2026-12-01）：WP12c 设计稿（notes/46）

- **设计完成（planned）**：真实 APFS 根走上游 userdata 模型——SHNGROOT 清单 + OS/SystemOS 双窗口 + /chosen/root-matching 按 OS 卷 UUID 匹配 + owner-root 认证体系。实测输入：OS 解码原始盘 12,155,163,136 B、SystemOS 3,303,014,400 B、镜像总量 ≈14.4 GiB；RamBlock 路被 DRAM 上限证伪，原生块驱动是唯一路。
- **拆分**：WP12c-1 Meson MMC 的 XNU 块驱动（长杆，生态首创；SD 口 0xffe05000/IRQ190 先行只读）；WP12c-2 userdata 镜像构建与写卡；WP12c-3 kernel7（owner-root 补丁/配置 + [userdata]/root-match）；WP12c-4 Data 种子；WP12c-5 首启探针。
- **待老板拍板**：介质 SD 先行（建议）+ 新购 32 GB TF 卡。未核四项列 notes/46 §6（窗口发布分工、owner-root 选型版本差、auth-blob 必要性、APFS 窗口属性）。

## 续78（2026-12-01）：WP12c 介质拍板 + WP12c-1 准备收尾

- **介质决定（老板）**：现有 TF 卡续用（此前故障疑读卡器）；SD 先行不变。配套：写大镜像换读卡器/口、写后全量回读 sha256 对报告值、卡容量未核待 agent 报（notes/46 §5 已更新）。
- **WP12c-1 准备完成**：参考源码齐（work/wp12c/refs/：ShengUfs、NativeUfs-alioth、NativeEmmc、Linux meson-gx-mmc.c、U-Boot meson_gx_mmc.c）。窗口发布分工已核（notes/46 §7）：驱动全包 GPT 找 userdata + SHNGROOT 校验 + SystemOS 先/OS 后发布；共享解析器需 512 B LBA 几何参数化。
- **下一步**：WP12c-1 驱动设计与骨架（notes/47 起草 + src 新组件），本地构建验证后才上机。

## 续79（2026-12-01）：WP12c-1 驱动设计（notes/47，planned→designed）

- **MesonMmc 设计定稿**：照 NativeEmmc 形状（主机层自由函数 + 布局层 + 根服务/窗口块设备两类）；主机层按 U-Boot meson_gx_mmc 原文——单描述符 DMA 直达内存（无 FIFO PIO）、CMD_CFG/ARG/DAT + STATUS 轮询、SM1 用 CLK_CO_PHASE_270、24 MHz 时钟源、识别 400 kHz/传输 25 MHz 起步。
- **关键假设**：A1/A2 时钟/pinmux/卡电源由盒子 U-Boot 配好并持续（每启从本卡读文件），探针 L1 回读寄存器验之，备选直写 HHI 时钟门。
- **探针分轮**：L1 驱动单独验（微型 SHNGROOT 镜像 + FNV 校验和，根仍走 RamBlock 桩、主线不回退）；L2 与 WP12c-5 合流。
- **下一步**：组件实现（src/MesonMmc-x96maxplus/）+ 本地构建验证。

## 续80（2026-12-01）：MesonMmc 组件实现 + 第十一轮包交付（implemented，未构建）

- **组件已写**（src/MesonMmc-x96maxplus/，MesonMmc.cpp 约 33 KB + README/AGENTS）：主机层照 U-Boot meson_gx_mmc（单描述符 DMA、CMD_CFG/ARG/DAT 顺序经 Linux 源码复核一致；R2 不带 NOCRC 已按两参考修正）；SD 初始化序（CMD0/8/ACMD41/2/3/9/7/16/ACMD6）；布局层 GPT(512B)+SHNGROOT（校验逻辑镜像 RootLayout.h）；发布层照 NativeEmmc（SystemOS 先/OS 后、发布线程、boot-arg meson-mmc=1/2/3 门控、MMC-DIAG 全程）。mapPhys 抄 NativeEmmc 的 IODeviceMemory 版；多块读失败补 CMD12。
- **接线已落仓**：board.toml include/archives、local.toml override、defconfig CONFIG_XNU_NATIVE_MESON_MMC=y、设备补丁 meson-mmc-personality.patch（本地洁净室验证：接在 arch 人格补丁后无 fuzz 干净应用）。
- **第十一轮包已交付** D:\caogao\wp9\ 并远端验哈希：wp9-round11-repos.tar.gz sha256 c1d82aef…、taskbook-wp9-round11.md sha256 3f5450ef…（含构建树 components.toml 追加条目原文与六道验收门）。
- **下一步**：老板转发第十一轮 → kernel7 构建（编译门在 lingling）→ 回收核验后组探针 L1 套件（微型 SHNGROOT 镜像待建）。

## 续81（2026-12-01）：探针 L1 套件预制（干跑验证通过，待 kernel7）

- **微型 SHNGROOT 镜像已建**（work/probeL1/make_micro_userdata.py）：4 MiB，sha256 c8f9cb46…；窗口 SystemOS@0x100000/1 MiB、OS@0x200000/2 MiB，内容为名字相关确定性图案；离线参考值（L1 判据）：SystemOS 头 64 KiB FNV=0x9e214734ed86fa25、OS=0xa42386302b3fcc0d（micro-userdata.json）。
- **整卡镜像管线已干跑通过**：make_card_image.py（sgdisk 建 GPT：p1 BOOT 120 MiB FAT32 + p2 userdata 4 MiB；mkfs.fat/mcopy 装 4 个启动文件——VM 新装 dosfstools/mtools）+ verify_card_image.py 独立验证（sgdisk -v 无问题、新写 GPT 解析、pyfatfs 回读四文件逐字节、清单重解析对报告）——以 K5 启动文件干跑，产物 probel1-card-dryrun.img sha256 12ccecf7…，判读 CARD IMAGE VERIFIED。
- **L1 轮次形态**：两启——L1a 载荷 meson-mmc=1（被动探，验 A1/A2 继承状态），L1b meson-mmc=3（初始化+解析+发布，FNV 对离线值）；第一判据是 GPT 卡能否照常走 cfgload 链（不行则回退 MBR 讨论）。kernel7 到手后以其组 uxboot 两变体、重跑本管线出正式卡镜像。

## 续82（2026-12-01）：第十一轮构建失败——clang-24 解析 MesonMmc.cpp 时 SIGABRT

- 四门过三：MesonMmc 为 local（feeds）、补丁 64（末条 meson-mmc-personality）、编译行在位；**build kernel rc=1**：clang-24（+assertions）在 ParseExternalDeclaration 深层帧崩溃（尾部帧 #49–#68 已拉回本地存 work/probeL1/r11-logs/），无 kernel7、无 prelink（树里的是 R10 遗留）。
- 截断根源已定位：build-arm-driver.py 失败时只把 stdout 尾 3500 字符抛给上层日志，但**完整输出写在构建树 build/meson-mmc/compile.log**。Muse 试经 \\wsl.localhost UNC 拉取失败（网络名找不到，WSL 未运行/路径不合），改走 agent 一行转发取回。
- 环境已排除（agent 实测）：内存/磁盘充足、无 OOM，dmesg 确认 clang 自身信号 6。
- 下一步：取回完整 compile.log 定位断言/首帧 → 针对性修 MesonMmc.cpp（11b 轮：先单独跑组件构建全量捕获、过后再全量构建）。

## 续83（2026-12-01）：第 11b 轮包交付——clang 崩溃二分定位

- 老板上传的是 R11 说明全文（118,220 B，与归档一致），完整 compile.log 仍未取回——并入 11b 步骤 0 由 agent 直接复制。
- **二分变体已预制**（work/probeL1/make_variants.py 从 v1 按段界机械切割+胶水代码，括号平衡与段存在性已验）：VD=v1 去 IODeviceMemory 直引（33,368 B）；VC=最小类（2,486 B）；VB=主机层+卡初始化+根服务（15,358 B，无布局/块类）；VE=VB+块设备类+发布线程+哑窗口（21,494 B，无布局层）。判读：VC 亦崩→注册/旗标问题非代码；VB 崩→主机层；VE 崩 VB 过→块类；仅 v1 崩→布局层。
- **11b 包已交付** D:\caogao\wp9\ 并验哈希：wp9-round11b-variants.tar.gz sha256 c1433e71…、taskbook-wp9-round11b.md sha256 a4108f46…。流程：取 full.log → VD→VC→VB→VE 单组件编译（全量日志）→ 首胜变体全量构建 kernel7。

## 续84（2026-12-01）：R11 崩溃根因定案（更正续82 的定性）+ 11c 包交付

- **根因（完整日志实证，component-MesonMmc-full.log sha256 80b193f5…，已拉回本地）**：MesonMmc.cpp:29 `#include <IOKit/storage/IOBlockStorageDevice.h>` file not found——build-arm-driver.py 仅对名单 ('NativeVirtioBlock','NativeRamBlock','NativeUfs') 追加 `-I build/storage-abi/include`（存储头文件在彼处），新组件不在名单。缺头文件→IOBlockStorageDevice 成 invalid decl→clang 在 kern/kalloc.h 类型特征求值时 RecordLayoutBuilder 断言 `!D->isInvalidDecl()` SIGABRT。**与源码构造无关**；续82 的"解析深层帧"定性据此更正：崩溃点在 MesonMmc.cpp:774 的类型特征求值，非解析递归。
- 11b 四变体同死于同一 fatal（二分前提被包含路径问题短路）；VE 日志的 10 处 designated-initializer -Werror 全部落在 XNU 自有头（vm_kern.h/IOLib.h/OSValueObject.h），疑为 invalid-decl 污染的次生现象，11c 编过与否即见分晓（RamBlock 含同样的 IOStorageDeviceCharacteristics.h 直引且干净编过，故不预改 v1 源码）。
- v1 完好：规范副本 sha256 624b09f0… 与 agent 保存的 stage-r11 副本一致。
- **11c 包已交付** D:\caogao\wp9\（taskbook-wp9-round11c.md）：恢复 v1（哈希门）→ build-arm-driver.py 名单加 'MesonMmc'（备份+diff 只一行）→ 单独编组件（全量日志即时拷出，rc=0 才继续）→ 全量构建 kernel7。

## 续85（2026-12-01）：R11c 结果与 11d 包——crc32 真错已修、告警口径已定

- **R11c（agent 报告+完整日志已拉回核对，component-MesonMmc-r11c.log sha256 576530b2…）**：v1 恢复哈希逐字合（624b09f0…）；两处 build-arm-driver.py 实体各一行替换（名单加 'MesonMmc'，改后哈希同为 1cbb0718…）；单独编组件 rc=1，无 fatal/无 SIGABRT（根因修复实证），剩 13 error：12 个 -Wmissing-designated-field-initializers 全在 XNU 自有头宏展开（vm_kern.h×2、IOLib.h×6、OSValueObject.h×2、本文件 660/774 两处 OSDefineMetaClassAndStructors 行×2）——本文件无任何指定初始化式，该告警为 clang-24 新增；1 个真源码错误为本组件 crc32 调用缺第三参（449 行，Muse 的笔误）。
- **修复（implemented，未 host-verified）**：MesonMmc.cpp v1.1——仅 449 行补 `, false`，sha256 632ab87a…；其余字节与 v1 一致（diff 门写入 11d 任务书）。
- **告警口径（Muse 定）**：仅对 MesonMmc 在 build-arm-driver.py 加 `-Wno-missing-designated-field-initializers`（组件条件块，插于 NativeOfflineGPU 块之前），与脚本既有同类抑制同理，不动其他组件构建。
- **11d 包已交付** D:\caogao\wp9\ 并验哈希：wp9-round11d-src.tar.gz sha256 2f292f59…、taskbook-wp9-round11d.md（本轮全文随聊天发出）。流程：换 v1.1（哈希+单行 diff 双门）→ 脚本 +2 行（diff 门）→ 单独编组件 → 全量构建 kernel7。

## 续86（2026-12-01）：复盘——WP12c-1 四轮（11/11b/11c/11d）的重复性问题（老板质询后自查）

本应一轮编过的组件烧了四轮，问题四处，全是本地可查清的：

1. **构建契约没追全（最贵）**：设计时读了 build-arm-driver.py 却没列全它按组件名分支的每一处，漏掉 storage-abi 包含路径名单——新组件恰是存储组件，漏的恰是最相关的一条。R11 构建直接死于缺头文件。属硬规矩 3「契约先行」的未执行，不是执行得不好。
2. **拿截断日志设计诊断轮**：R11 报告明说日志只有尾部 3,501 B，我却按尾部 Parser 帧推断「源码构造触发 clang 崩溃」并据此做了四个二分变体（11b）。完整 compile.log 的第一行就是缺头文件的 fatal；该文件在 R11 时已存在于构建树，我在 11b 里把它列为"步骤 0"而不是设计整轮之前的前置——赶进度压过了先取证。11b 四变体同死于同一 fatal，二分被短路，整轮只买到一个本可 30 秒读到的事实。
3. **自有代码没做调用点核对**：crc32 定义 3 参、449 行调用传 2 参——最基础的编译错误。本地无 XNU 编译环境属实，但调用点↔定义的机械核对不需要编译环境，我只验了结构（段界/括号平衡）没验语义，该检查根本没在流程里。
4. **任务书路径凭本地镜像布局断言**：11b 写的 compile.log 与 drivers 路径两处皆误（远端是 out/<board>/<profile>/<board>/tree/ 解析布局），靠 agent 自行定位+报告偏差兜底。与 K4 文件表同病：手写具体值而不对实物/实测记录。

处置：四条已写入 work/执行前检查清单-防自证清单.md 新增 E 节（名字分支机械列全、诊断轮次完整日志前置、调用点↔定义机械核对、远端路径抄实测）。做对的部分（不抵过，仅存档）：R11 起完整日志的追索与逐行读、修复皆最小且证据钉死（名单一行、crc32 一行、告警仅本组件作用域）、v1 完好性靠哈希链保住、盒子全程未上电无硬件风险。

## 续87（2026-12-01）：11d 任务书发送前复核（按新 E 节执行，老板问"要优化吗"后）

- **脚本镜像一致性**：本地 wp9-build 的 build-arm-driver.py sha256 bf3cbcf7…63fd5 与 lingling 两处实体（11c 报告值）逐字一致——11c/11d 的锚点行文本可信。
- **名字分支列全（E 节第 1 条）**：grep scripts/ 全部组件名分支——build-sheng-source-* 只服务 ShengUfs 生态、build-virtio-mmio-bindings 的 choices 不含 MesonMmc 且其调用来自 RamBlock 自身的目录 build 规格；MesonMmc 目录条目 build 规格仅 ["build-arm-driver.py","MesonMmc"]，outputs=build/meson-mmc/libMesonMmc.a，无附加步骤。build-arm-driver.py 内与 MesonMmc 相关的分支只有已处理的两处（storage-abi 名单、组件条件块）。
- **调用点机械核对（E 节第 3 条）**：自写脚本提取 v1.1 全部自有函数定义（14 个）与调用点逐个对元数，另对全部 IOLog 做格式符↔实参计数核对——**0 问题**（含已修的 crc32 449 行）。
- **任务书优化一处**：§5 加「日志保全通用条款」——任一步 rc≠0 先拷完整日志再停手，build kernel 步内失败另拷该次 compile.log 为 component-MesonMmc-r11d-full.log（11b 截断日志教训的制度化）。修订版已重传 D:\caogao\wp9\ 覆盖旧版（旧版老板未转发，无双版本风险）。

## 续88（2026-12-01）：R11d 结果——组件编过、链接漏拉；11e 包交付

- **R11d（报告 f7db5e63…，要点已核）**：v1.1 双门过（632ab87a…、对 v1 仅 449 行一行 diff）；脚本两处 +2 行（改后 cde2e2c6…）；单独编组件 **rc=0**（成功行原文在案，compile.log 空）——crc32 修复与告警口径实证生效。但全量构建产物与 kernel6 逐字节相同（5bdfafda…）：libMesonMmc.a 编出（strings MMC-DIAG 45 / MesonMmc 204）却未被链接，kernel.macho strings 0/0。agent 按门停手且拒绝改名假产物，处置正确。
- **根因（Muse 本地追链实证）**：kernel.py 的 xnu_env 把 defconfig 每个 CONFIG_XNU_* 泛化翻译为 XNU_* env（故 agent 报告「.config 无脚本读取」不确——翻译是泛化的，缺的是消费者）；build-xnu-4k-baseline.sh 对每组件有硬编码 force_load if 块（UFS 块 652–657 行为模板），MesonMmc 无此块，归档无引用者，ld 不拉入，rc 照样 0。
- **Muse 的复核失误（记账）**：11d 发送前 E 节第 1 条自查时 grep 带了 `--include='*.py'`，范围自限于 Python 文件，漏掉 .sh 的基线脚本——清单已补注「不限文件类型 + 追到最终消费者」。这是续86 复盘后第一轮就复发的同类问题，性质记明。
- **11e 包已交付** D:\caogao\wp9\（taskbook-wp9-round11e.md）：两处基线脚本在 ADRENO 块前插入 6 行 MesonMmc force_load 块（镜像 UFS 块；改前哈希门 490e362d…、diff +6/-0 门、锚点唯一性门）→ 四步构建 → 验收门含 kernel sha ≠ kernel6、kernel 本体 strings 与归档计数一致（45/204 为 11d 实测参照）。无源码包（本轮零源码改动）。

## 续89（2026-12-01）：kernel7 回收核验通过（E0066/F0057）+ 探针 L1 套件交付

- **kernel7 回收核验（Muse 本地）**：经老板 Drive 链接取回 macho/json，大小与 sha256 与 agent 报告逐字合（3f1a6345…/947047fb…）；strings 本地复测 MMC-DIAG 45 / MesonMmc 141；json 内 candidate_sha256 与 macho 一致，components 31 条 kext 与 kernel6 同构（MesonMmc 为静态归档不在此列，符合预期）。**WP12c-1 完成度：host-verified**。
- **L1 套件组装（Muse 本地，全程独立验证）**：payload 固定 52 MiB 卷吸收 +16,384 B 内核增长，uxboot 两变体均恰 54,908,928 B（已证尺寸级不变）；make_payload_l1a/l1b（K5 制作器机械适配：kernel7 钉、args 加 meson-mmc=1/3）+ 独立验证器 58/58×2（pyfatfs 回读六文件哈希全合，toml 钉由生成脚本自字面量计算）；GPT 卡镜像两张过 verify_card_image（GPT CRC、FAT 四文件逐字节回读、SHNGROOT 窗口重解析），sha256 L1a 25fdc3eb…/L1b f68801ea…，.gz（各约 10.7 MB）已 SCP 至 D:\caogao\wp9 并远端验哈希。
- **L1 任务书已交付**（taskbook-probeL1.md，远端哈希 cd5d6f3a…）：整盘写卡（目标设备确认+回读 128 MiB 哈希门）→ L1a 被动探针 → 换镜像 → L1b 全程发布；判读锚点：CMD17 ok=1/sig510=55aa、card ready、userdata lba 247808..255999、双窗口 FNV（0x9e214734ed86fa25 / 0xa42386302b3fcc0d）、published window 两条（SystemOS 先行）；终点对照 K5 桩根 panic。

## 续90（2026-12-01）：探针 L1a 结果（E0067）+ 第十二轮包交付

- **L1a 分项结论**：GPT 整盘写卡+回读哈希全合；**GPT 卡启动链首次成立**（PART_TYPE_EFI、四文件全读、无回退 eMMC）；kernel7 本体与 meson-mmc=1 参数无误；内核达 K5 桩根终点。**驱动未启动**：PERSONALITY_CFLAGS 缺 -DXNU_NATIVE_MESON_MMC=1，personality 条目被 #if 守卫编译掉（内核无 '= MesonMmc' 串）。L1b 同内核必同结果，按预案未跑——判读纪律正确。
- **Muse 记账（同族第三次）**：组件接线点是三个独立消费者——包含路径（11c）、链接归档（11e）、personality 编译旗标（本轮）；我追链两次各止于一处。已按「同类组件之名扫全树」法补扫：以 RamBlock 与 NativeUfs 两 sibling 之名扫全部构建机械（scripts/unixnu/kits/templates/package/profiles），其余命中皆不在本构建路径（cpu-desktop 专用、sheng 源存储生态、RamBlock 自有 bindings、UEFI 侧 RamDisk、检查脚本未入构建步）；UFS 在基线脚本仅三处（93 行 sheng 耦合守卫与 WP12c-1 无关、229 行 personality、653 行 force_load）。接线点清单至此有机械扫据。
- **第十二轮包已交付**（taskbook-wp9-round12.md，远端哈希 4581e8c1…）：基线脚本 UFS personality 块后 +3 行（备份 .r12；改前哈希门 14d10331…=11e 后现值；**改后预算哈希 9f42d82e…**——Muse 镜像施加 11e 编辑后与 agent 报告的 14d10331… 逐字复现，证镜像与贵机文件全同，故预算值可作强门）→ 四步构建 kernel8 → personality 门（'= MesonMmc' 串在位）+ 常规门。kernel8 回收后 Muse 重组 L1 套件再上机。

## 续91（2026-12-01）：等待 kernel8 期间的本地推进（老板指示"找点事做"后）

- **notes/48 组件接线图**：MesonMmc 五轮实证的全部接线点成文（目录条目/设备仓三件/personality 补丁/build-arm-driver 名单/基线脚本两处 + 每点缺失后果 + 不在路径上的同名物判定），后续组件照图核对。
- **notes/49 WP12c-2 准备**：真实 userdata 布局定数——OS raw 12,155,163,136 B（对齐 12,156,141,568）、SystemOS 3,303,014,400 B、镜像总 15,460,204,544 B（14.398 GiB）；**卡容量销账**：L1a 实测 29.13 GB（≈27.13 GiB），整卡需约 14.52 GiB，余 12.6 GiB。未核两项已定义：OS 卷 UUID 取值法（APFS NXSB→checkpoint→omap→APSB 离线解析，WP12c-2 第一项）、窗口 size 字段语义对 RootLayout.h 原文定。
- **L1 重组管线成文**：work/probeL1build/rebuild_l1.py（参数化内核路径/哈希/标签，一键：生成制作器→双 payload→58/58 独立验证→卡镜像→独立验证→gzip→脚本生成文件表），kernel8 回收后直接跑，不再手工逐步组装。

## 续92（2026-12-01）：WP12c-3 owner-root 审计完成（notes/50，本地读码，未上机）

- **重大认知修正**：owner-root 8 补丁（null-root-media、crypto-probe、binding-audit、boot-manifest、cache-carrier、systemos-mount、z-air-init、skip-launch-constraints）全部在 arch 系列（33/37–42/56 行），**kernel6 起已随每次构建进入源码**；notes/46 §6「kernel6 不含 owner-root」的说法据此更正为：补丁在、旗标（defconfig CONFIG_XNU_OWNER_ROOT_AUDIT/TRUST 等）未开、驱动钩子未实现。完成级：审计 planned→分析完成（本地证据为补丁原文与 arch 系列，非 E 号登记，属读码结论）。
- binding-audit 改的正是 K5 panic 点（bsd_init 根认证）：AUDIT 记录 + TRUST 在「只读挂载且 native_verified_block_root_authorized(dev_t) 授权」时放行。驱动义务只有两钩子（volume_device 按 UUID 定位窗口媒体、root_authorized 按 dev_t 反查窗口），NativeEmmc 在驱动内实现且仅此两个（904/985 行），同 iPadOS 17.7.11 真机已证。
- **分阶段选型**：阶段一仅 AUDIT+TRUST+MesonMmc 两钩子过根认证；VERIFIED_ROOT_PROBE 的所有者签名块策略工作流（RSA 密钥/签块表/套件归档生产链）是 ShengUfs 发布策略要求、非根认证放行必要条件，阶段一不开；BOOT_MANIFEST/CACHE_CARRIER/CACHE_MOUNT 按后续阶段与真机报错再加。
- cache 补丁硬编码 UUID（根 04769D26-…、缓存 8846FE78-…）疑为 21H461 OS 镜像卷 UUID，须以我方 IPSW 的 APFS 离线解析实测对位（WP12c-2 前置任务进行中），不预设。

## 续93（2026-12-01）：WP12c-2 输入实测收口（E0068/F0058）+ 一处重大数字更正

- **更正**：notes/46 的 OS 解码尺寸 12,155,163,136 B 错误（约真实值 2 倍，解剖期测量出错环节未核明）。实测（work/ipsw/apfs_volumes.py，koly/blkx 块表 + LZFSE 解码，MBR 块 55aa 验路）：OS 解码总 6,077,580,800 B（块扇区和 = dmg 内 GPT 声明 = NXSB 4096×1,483,776，三源一致）；SystemOS 是裸 APFS 容器 3,303,014,400 B。userdata 总量 15,460,204,544 → **9,382,658,048 B（8.738 GiB）**；notes/46/49、MEMORY 已同步更正并留痕。RamBlock 排除结论不变（8.74 GiB 仍远超 DRAM 可用区）。
- **卷 UUID 实测齐备**：OS 卷 04769D26-2CA0-4825-B443-E2E5F88300F2、SystemOS 卷 8846FE78-2910-4297-AF97-D59BB6F8FC16（APSB 偏移 240 直读；与 cache-carrier/systemos-mount 两补丁硬编码常量逐字节互证）。root-matching 与 WP12c-3 两钩子的 UUID 输入全部到位；原计划的 omap 遍历不需要（两容器各只有一个卷）。
- 副产物：UDIF 块表解析要点入工具 docstring（blkx Data 自 204 起 40 B 记录 = mish 64 B + 140 B 校验区 + 块记录）；sysos.dmg 裸容器副本已留在 work/ipsw/ 备 WP12c-2 制作器本地自检。
- 当前状态：WP12c-3 审计（续92/notes/50）+ WP12c-2 输入（本续）双双收口；主线仍等 kernel8（第十二轮）→ L1 重跑。

## 续95（2026-12-01）：第十二轮结果——旗标对、对象 stale（E0069）

- 第十二轮：两处脚本改后哈希与 Muse 预算 9f42d82e… 逐字合、diff +3/-0、四步 rc 全 0、补丁 64——但 kernel 与 kernel7 逐字节同（3f1a6345…），`= MesonMmc` 仍 0。agent 按门禁停手、未改名 kernel8，处置正确。
- 根因（Muse 验原件 KernelConfigTables.cpo-r12.json 副本：9,204 B，与 agent 报 9,203 B 差 1 B 为复制尾差，不影响结论）：该对象 18:35 编译记录的 defines 只有 XNU_NATIVE_PAN/AES/RAM_BLOCK，无 MESON_MMC；源 mtime 18:06 < 对象 18:35，make 不追踪 CFLAGS 变化 → 不重编。
- **潜在缺陷定位**：基线脚本对每个旗标敏感对象都设「戳」失效机制（.native-mobile-display-mode→IOUserClient.cpo、.owner-root-probe-mode→bsd_init.o、.owner-boot-manifest-mode→IOKitBSDInit.cpo+kern_exec.o），唯独 KernelConfigTables.cpo（PERSONALITY_CFLAGS 的唯一消费者，脚本 240 行 CFLAGS_ADD）没有戳——PERSONALITY_CFLAGS 自对象建成后首次变化即中招。WP12c-3 的 AUDIT/TRUST 旗标走 owner-root 戳路径，已有保护（notes/50 补记）。
- 第十三轮任务书已出（work/probeL1/taskbook-wp9-round13.md）：照脚本自家戳体例给 KernelConfigTables 补 5 行戳块（锚点 EXTRA_MAKE_ARGS 行后），预算改后哈希 df0a4ee5…（镜像由 pristine 经 11e/12 两编辑逐级哈希复现 490e362d→14d10331→9f42d82e 后预算，镜像存 work/wp9-build/mirror/ 防 /tmp 丢失）；验收门新增戳生成 + cpo.json defines 含 MESON_MMC 两项重编证据门。

## 续96（2026-12-01）：kernel8 本地复验 + L1 套件重组交付（E0070 已登记）

- kernel8 经 Drive 回收，Muse 本地复验全合（见 E0070）。L1 套件以 rebuild_l1.py 一键重组：两 payload 各 58/58、两卡镜像各过独立验证；文件表脚本生成——card-L1a-k8.img.gz 10,662,596 B sha256 197e6a60…407a（img 4e0b2746…）、card-L1b-k8.img.gz 10,662,595 B sha256 6125ca23…cb8b（img c8d5527d…）。
- 两 .gz 已 SCP 送达 lingling D:\caogao\wp9\，远端 certutil 哈希与本地逐字合，交付闭环。L1 重跑任务书已出（work/probeL1/taskbook-probeL1-rerun-k8.md），待老板转发。
- 工具记账：~/.ssh/proxy_connect.py 是旧版（小缓冲），tvbox/work 的是调优版；SSH/SCP 须带 -i /home/hatch/.ssh/id_ed25519 + IdentitiesOnly + /tmp 调优版代理，直连别名会走旧代理失败/慢速（已记 TOOLS.md）。

## 续97（2026-12-01）：L1a-k8 真机首跑结果（E0071/F0059）+ v1.2 修复 + 第十四轮任务书

- L1a-k8：写卡/回读/GPT 启动链全过；**MesonMmc 真机首次启动**（MMC-DIAG start mode=1 + snapshot，控制器寄存器可读）——personality 闭环坐实。但首条 CMD17 即 Kernel data abort：sendCommand 177–179 行三处 write32 实参反序（v1.1 缺陷，个数/类型皆合故编译全绿、kernel7 时代因驱动未启动而未暴露）。agent 符号化定位与 Muse 源码全量亲核一致；L1b 按书未跑。
- **v1.2 已修**（canonical MesonMmc.cpp，仅三行对调，sha256 a83d72fb…00ad）；按清单新补的「实参角色/顺序」条对全部访问器调用点审计零问题。清单缺口（只验个数未验角色）已补条并注明缘起。
- 第十四轮任务书已出（work/probeL1/taskbook-wp9-round14.md）：lingling 侧同三行改（改前 632ab87a…/改后 a83d72fb… 双哈希门）+ 四步构建 kernel9 + 常规门（= MesonMmc 1、MMC-DIAG 45、MesonMmc ≥142、sha ≠ kernel8）。其后 Muse 重组 L1 套件再跑两启，WP12c-1 方可定级。

## 续98（2026-12-01）：kernel9 核验 + L1 套件（k9）重组交付

- kernel9 经 Drive 回收，Muse 本地复验全合（E0072）：51,134,464 B / f78e2762…，strings 45/142/1/1，json candidate 哈希一致。
- L1 套件换 kernel9 重组（rebuild_l1.py tag k9）：两 payload 独立验证 58/58（交付前 Muse 从正确路径复跑确认——probeL1build/l1a|l1b 内的 verify 副本是 18:51 旧布局残留，其 REFIMG 相对路径已失效，勿用；正本在 probeL1build/ 层）、两卡镜像 CARD IMAGE VERIFIED、uxboot 均 54,908,928 B。
- 两 .gz 已 SCP 送达 D:\caogao\wp9\，远端 certutil 哈希与本地逐字合（5ce1adc3…/caa75abf…）。重跑任务书 work/probeL1/taskbook-probeL1-rerun-k9.md 已交付老板转发：L1a 预期新增 passive CMD17 ok=1/sig510=55aa，L1b 仍为首跑。

## 续99（2026-12-01）：L1a-k9 静默停住（E0073/F0060）+ v1.3 + 第十五轮任务书

- L1a-k9：write32 修复真机证实（abort 消失），新症 CMD17 不返回、120 s 静默无 panic。Muse 拉回日志原件并做全面定界分析（notes/51）：卡点在 snapshot 与 CMD17 结果打印之间，分配段反证完成、轮询有界；排除命令字/写序、dram-quirk、分配模式三项；头号假设为厂商 U-Boot 在 START(0x40) 留下的描述符引擎忙状态（未核）。
- v1.3 已出（sha256 2eef8527…aab0a2c3）：START 取证+归零、CMD_RSP=0 对齐 Linux 写序、mode-1 分段/轮询进度打印（MMC-DIAG 45→51）；机械核对全过（访问器角色审计 CLEAN、新打印格式逐条目视）。全文已 SCP 至 lingling D:\caogao\wp9\MesonMmc-v1.3.cpp 并验远端哈希。
- 第十五轮任务书已出（work/probeL1/taskbook-wp9-round15.md）：源码同步（双哈希门）+ 四步构建 kernel10（MMC-DIAG 门改为 51）。其后重组 L1 套件再跑两启——L1a 将同时取证 START 继承值与卡点落点。

## 续100（2026-12-01）：备份定向挖掘 MMC 线索（E0074，notes/52）

应老板问，对 bf01-extract 做 MMC 定向挖掘：uxdtb=CE_FLASH losdtb 逐字节同（出处钉死）；原厂 sd 节点三份互证无 resets/无 dram-quirk（F0060 排除项再确认）；跑得通的内核皆 mainline meson-gx-mmc（与我方同源，差别在框架级初始化）；厂商 U-Boot 定版 2015.01（2020-08-17，Amlogic 分支）——交接状态出自它而非 mainline，START 假设保持头号。Slimbox 厂商内核留作假设落空时的下一矿脉。第十五轮（v1.3→kernel10）仍待转发，START 快照即决定性取证。

## 续101（2026-12-01）：kernel10 核验 + L1 套件（k10）重组交付

- kernel10 经 Drive 回收，Muse 本地复验全合（E0075）：51,134,464 B / f120d439…，strings 51/142/1/1，json candidate 哈希一致。（r15 报告原件本轮未上传，其哈希链为 agent 报告值，已在 E0075 标注未核。）
- L1 套件换 kernel10 重组（rebuild_l1.py tag k10）：两 payload 独立验证 58/58（交付前复跑）、两卡镜像 CARD IMAGE VERIFIED、uxboot 均 54,908,928 B。
- 两 .gz 已 SCP 送达 D:\caogao\wp9\，远端 certutil 哈希与本地逐字合（ec870a03…/8cd01392…）。重跑任务书 work/probeL1/taskbook-probeL1-rerun-k10.md 已交付老板转发：L1a 首要取证 snapshot 的 start= 原值与（若再停）最后一条 MMC-DIAG 的卡点落点；L1b 仅 L1a 全过才跑。

## 续102（2026-12-01）：L1a mode 1 真机验证通过（E0076/F0061）+ v1.4 热路径 + 第十六轮任务书

- **里程碑：WP12c-1 被动读真机验证**——L1a-k10 八条诊断全序，CMD17 ok=1 / resp=0x900 / sig510=55aa，A1/A2 证实，终点桩根 panic。START 继承值实测 0x0，F0060 头号假设推翻（已在原条更正；k9 停住成因未隔离、记未定、不再追）。
- L1b 卡 initCard 冷初始化（dma ready 后静默，落点未证）。v1.4 已出（sha256 e9ea184b…5eae）：mode 2/3 热路径优先（继承状态 findLayout、GPT 导出卡大小、冷 init 降为回退）、verbose 全 mode、initCard 阶段打印；MMC-DIAG 51→58；机械核对全过。全文已 SCP 至 lingling 并验远端哈希。
- 第十六轮任务书已出（work/probeL1/taskbook-wp9-round16.md）：同步 v1.4 → kernel11（MMC-DIAG 门 58）。其后重组 L1 套件，只需重跑 L1b（mode 3 热路径全程：warm layout ok → FNV → 发布序）。

## 续103（2026-12-01）：kernel11 核验 + L1 套件（k11）重组交付

- kernel11 经 Drive 回收，Muse 本地复验全合（E0077）：51,134,464 B / 748c2d33…，strings 58/142/1/1，json candidate 哈希一致；r16 报告链验原件通过（同时追认 r15 报告链值）。
- L1 套件换 kernel11 重组（rebuild_l1.py tag k11）：两 payload 独立验证 58/58（交付前复跑）、两卡镜像 CARD IMAGE VERIFIED、uxboot 均 54,908,928 B。
- 送达插曲：VM 重启清掉 /tmp 的 proxy_connect.py 且 known_hosts 丢失条目，已从 workspace 恢复脚本并以 accept-new 重新登记主机密钥；两 .gz 已 SCP 送达 D:\caogao\wp9\，远端 certutil 哈希与本地逐字合（df32b225…/c68d992c…）。L1b 重跑任务书 work/probeL1/taskbook-probeL1-rerun-k11-l1b.md 已交付老板转发（仅一启，mode 3 热路径全程判据）。

## 续104（2026-12-01）：L1b-k11 双故障定界（E0078/F0062）+ v1.5 取证版 + 第十七轮任务书

- L1b-k11：热路径 CMD17(arg=1) spin=0 报完成但数据无 GPT 签名，EOC 其后自行变 0——完成沿不可靠（疑轮询提前退出与 memcpy 赛跑，未证）；冷路停在 init: begin 后、clock 打印前（CLOCK 写为首要嫌疑，未证）。参考原文复读：主线 U-Boot/Linux 均命令后 W1C 清 STATUS + 长超时，与本驱动命令前清的纪律差异在案。
- v1.5 已出（sha256 809af749…f346）：pre/settled 状态取证（settled 带 5 ms 沉降窗）、GPT 失败转储 scratch 头、initCard 逐步打印、冷路全程不写 CLOCK；MMC-DIAG 58→65；机械核对全过。全文已 SCP 至 lingling 并验远端哈希（本轮起执行传输预检：先恢复代理脚本）。
- 第十七轮任务书已出（work/probeL1/taskbook-wp9-round17.md）：同步 v1.5 → kernel12（MMC-DIAG 门 65）。其后只重跑 L1b：一轮同时回答热路径数据问题与冷路落点。

## 续105（2026-12-02）：第十七轮构建失败（E0079，我方准备缺陷）+ v1.5.1 + 17b 任务书

- 失败点：v1.5 删掉两处 setClock 调用后留下无调用点的定义（匿名命名空间、内部链接），被 -Werror unused-function 拦下。agent 同步门全过后按任务书停手，处置无误。我的出门检查不含「删调用点后的定义处置」，且曾预判非静态不报警告而未 grep 验证——防自证清单已加此条。
- v1.5.1：整段删除 setClock 定义（单点改动，余与 v1.5 逐字同），sha256 ae122a1d…1348，MMC-DIAG 65、审计 CLEAN、死符号扫描过；已 SCP 至 lingling 并验远端哈希。
- 17b 任务书已出（work/probeL1/taskbook-wp9-round17b.md）：同步 v1.5.1（附 diff 形态门：单 hunk 仅删 14 行）→ kernel12，验收门与十七轮相同。

## 续106（2026-12-02）：第十七轮 b 再失败（E0080，同根二连）+ v1.5.2 + 17c 任务书

- 失败点：setClock 独用的 3 个 CLK_* 常量成孤儿（-Wunused-const-variable）。v1.5.1 的死符号扫描名单是我手挑的 6 个函数名——「对照清单须机械生成」的错误在更深一层重演，清单条目已强化为脚本机械提取全部文件作用域符号。
- v1.5.2：删 3 常量（余逐字同），sha256 4378bf4d…a28；机械复扫全文件 54 个符号 DEAD=NONE，MMC-DIAG 65、审计 CLEAN；已 SCP 至 lingling 并验远端哈希。
- 17c 任务书已出（work/probeL1/taskbook-wp9-round17c.md）：同步 v1.5.2（diff 门：单 hunk 删 4 行）→ kernel12，门不变。

## 续107（2026-12-02）：kernel12 核验 + L1 套件（k12）重组交付（工具链缺失，等价验证）

- kernel12 经 Drive 回收，Muse 本地复验全合（E0081）：51,134,464 B / 9ffaf728…，strings 65/142/1/1，json candidate 哈希一致；r17c 报告链验原件通过。
- 环境插曲：VM 替换后 mkfs.fat/sgdisk/mtools 缺失（系统 apt-get update 长时间挂起），rebuild_l1.py 的卡镜像步跑不了。改法：两 payload 照常由原流水线产出并过独立验证 58/58；卡镜像以 k11 已验模板为底、仅在 p1 内用 pyfatfs 换入新 uxboot.img（其余字节不动）。验证等价口径：p1 外字节与模板逐字同、userdata 分区与微镜像逐字节同、四文件经 pyfatfs 抽出与源文件逐一全等——verify_card_image.py 本身依赖 sgdisk 未能跑，已如实记档。
- 两 .gz 已 SCP 送达 D:\caogao\wp9\，远端 certutil 哈希与本地逐字合（56d885e2…/23b8036b…）。L1b 重跑任务书 work/probeL1/taskbook-probeL1-rerun-k12-l1b.md 已交付老板转发：v1.5 四点状态 + scratch 转储，一轮定论热路径数据问题与冷路落点。

## 续108（2026-12-02）：三启证据 + 续107 更正（L1b 套件装错内核）+ 更正卡 k12r

- **更正**：续107 交付的 card-L1b-k12 内核实为 kernel11/v1.4（E0082 有完整证据链：产物时间戳 + 验证器内嵌 pin）。rebuild_l1.py 在 l1a 制卡步中断后 l1b 全套旧产物未更新，我的 58/58 是旧对旧自洽。续107 中 L1a 部分无误（其 payload 为本轮新制），L1b 部分作废。防自证清单已加「验验证者」条。
- 三启仍产出真实证据（F0063）：U-Boot 400 kHz SD 识别间歇超时、refix 40 MHz（gadjust=0x172000）可救、一次回退 eMMC；v1.4 暖读 LBA1 签名本轮通过、CMD18 分区项 CRC 不符（镜像 CRC 经 PC 复算正确），冷路 init: begin 静默可复现。
- 更正卡：l1b payload 本轮新生成（验证器 pin 先断言 = 9ffaf728… 后 58/58），手术换入模板并内容验证，以 card-L1b-k12r.img.gz 送达 lingling 验哈希（21207c3a…f4d；解压 img 6acf45aa…a33）。b6 任务书已出：首跑真正的 v1.5.2，含「日志必须出现 cmd pre status」的自检门与 U-Boot 回退时允许一次断电重试的条款。

## 续109（2026-12-02）：参考精读（notes/55）定 v1.6 方向

- 精读 NativeEmmc 全文、主线 meson-gx-mmc.c 全文、ShengUfs 布局读，对照 MesonMmc.cpp 出 14 条差异（notes/55，逐项行号）。定案见 F0064：0x1ff2000 是干净完成（坏在数据通路）；CMD12 成功路径缺失、零重试、单见证完成三处纪律差距；分块上限 512 溢出 LENGTH 字段为确定缺陷（与 GPT 故障无关、窗口读必踩）。
- v1.6 修法分两档：结论级 = CMD18 成功后补 CMD12 + 发命令前等停稳、分块上限 511、布局读 ≤3 次重试；假设级 = GPT 条目改 CMD17 逐块（解耦多块通路 + 定位坏块）、同 LBA 重读比对诊断。b6 任务书不改（取证项不变），其 settled/转储数据回来后与本笔记合定 v1.6。

## 续110（2026-12-02）：b6 定案延时原语挂死（E0083/F0065）+ MesonMmc v1.6

- b6（更正卡 k12r）：v1.5.2 首跑，自检门通过；MMC-DIAG 6 行止于 poll exit。源码逐字核对：poll exit 与 settled 两打印间只有 settle 的延时调用一条语句——挂点定案。pre status 0x1ff0000 另证 W1C 清状态生效。
- F0065：本移植内核延时原语在驱动上下文不返回；MMC 历次静默挂起（settle、冷路 CMD0 后）都坐落在其调用点；无延时的 mode 1 路径各版本皆通。
- MesonMmc v1.6（39,004 B，sha256 4dfa6e90…fb39，已送达 lingling 验哈希）：删全部 4 处延时调用改 spinPause 计数自旋；CMD18 成功路径补 CMD12（readBlocks 与窗口读两处）；findLayout 整体重试 ≤3（read+validate 为重试单位）；窗口读分块上限 511。本批归因声明：延时修复由 settled 打印单独验，CMD12 与重试的单独归因放弃（清单规则 8）。机械核查：IODelay( = 0、MMC-DIAG IOLog 串 66、括号平衡、新符号引用计数齐全。
- 第十八轮任务书（同步 + kernel13）已交付；其后 Muse 重组套件、b7 上机（判据：settled 出现 = 延时定案证实；warm layout ok 与否 = 数据通路下一步）。

## 续111（2026-12-02）：WP12c-2 制作器与本地全量验证完成（notes/56）

- make_userdata.py + 独立 verify_userdata.py（不共用解析代码）落地 work/wp12c/；清单线格式经微型实现、上游 userdata.py、ShengUfs RootLayout.h 三方对照一致（version 1 子集）；条目顺序按 notes/54 生产定稿（OS、SystemOS——微型 L1 镜像的 SystemOS、OS 顺序是桩盘特例，解析器不依赖顺序）。
- 本地全量物化 userdata.img：9,382,658,048 B，整图 sha256 fd43ee7035ce185ce4215ac93fdc006fd784a54b3b7442e21457c226cbe03093（Muse 复算合）；独立验证 43/43 PASS；成品清单另经 ShengUfs 自带 RootLayout.cpp 生产解析器解析通过（独立实现印证）。
- 下一步：制作器+验证器+预期哈希交付 lingling，由其从本地 IPSW 重建并复得同一整图哈希（跨主机复核），不搬运 8.8 GiB 成品。前置未核：IPSW 是否已在 lingling D:\caogao\ipsw\。
- 附带解决：notes 编号撞车已由改号消解——清单语义定稿现为 notes/54，notes/51 专属 L1a-k9 分析。

## 续112（2026-12-02）：跨语料分析（notes/57）——延时机制定案、寄存器语义双来源

- F0065 机制补完：IODelay 在可阻塞上下文阻塞于定时器唤醒，CPU 未登记 idle exit latency 时全程如此；登记点 ArmCpu boot-arg armcpu-idle-latency-us（默认 0），本项目从未喂过。五环证据（ShengUfs CompletionWait.h、UniXNU ufs.md、上游/本项目 ArmCpu、本项目 boot-args 实测、定时器单点启用）见 notes/57 §1。v1.6 不因此修订（spinPause 独立成立）；另备判别实验：kernel12 + boot-arg armcpu-idle-latency-us=10000 一启定机制（套件 Muse 本地组装中）。
- F0064 解读升级双来源：厂商 cpu_sdio.h 与主线位定义低 28 位逐位一致；TRM 无公开本已如实记未核。附带：快照 clock=0x10000259 按厂商 CLOCK 结构解码 = div 25 / MPLL / core phase 180° / tx·rx 0，与主线 clk_init 一致——「继承相位不动」再获一证。
- 覆盖图未开大项（notes/57 §3）：Slimbox 备份未解包、xnu 本体源码不在本地、UniXNU devices 1300+ 篇设备报告按名查用、UniXNU 网站未系统通读、LOS/CoreELEC 内核未做子系统级深挖。

## 续113（2026-12-02）：第十八轮通过（kernel13）+ b7arg 机制证实 + WP12c-2 待 IPSW

- 第十八轮（E0084）：v1.6 同步门全过、四步 rc 全 0，kernel13 产出（43414b20…02c7，待 Muse 回收复验），lib MMC-DIAG 66。
- b7arg（E0085）：唯一变量 armcpu-idle-latency-us=10000 在位经命令行证实；settled ×6、冷路越过 CMD0 延时点——F0065 延时机制端到端真机证实、关闭。暖读本启数据全零（又一坏形态）；冷路新落点 CMD8 无响应（status=0x1ff2400 resp=0），首疑 initCard 的 CFG 写值 0x804f90（对照继承 0x4791），待暖路定案后单独处置。
- WP12c-2 跨主机复核：前置门停手（IPSW 未到位；空间与材料门均过），IPSW 下载完成后重跑。
- 下一步：kernel13 经 Drive 回传 → Muse 复验 → 组 b8 套件（v1.6：spinPause + CMD12 + 重试 ≤3 + 511 上限；判据：settled 出现、暖布局在重试内成功与否、FNV/发布/桩根终点）。

## 续114（2026-12-02）：kernel13 复验通过、b8 套件交付；IPSW 已到位

- kernel13 经 Drive 回收，Muse 验原件全过（E0086）：43414b209f…d02c7、json candidate 合、strings 66/1/1。
- b8 套件：l1b13 变体新生成（验证器 pin 先断言）、58/58；卡镜像改同尺寸原位簇链覆写（pyfatfs 写路径 FREE_CLUSTER 报错，读路径正常）；card-L1b-k13.img 5934624b…c6、.gz 84108954…4c4 已交付验合。b8 任务书已发（标准参数，验 v1.6 自足性 + 暖路重试/CMD12）。
- IPSW 已由老板下载至 D:\caogao\IPSW\（其报路径，大小写不敏感与任务书门 D:\caogao\ipsw\ 等价）；WP12c-2 跨主机复核可随时重跑（前置门验全哈希）。

## 续115（2026-12-02）：b8 结果登记（E0087/F0066），五源分析启动

- 身份门过：标准参数 settled ×10，v1.6 自旋延时自足证实。暖布局三次尝试确定性全零、未到 CRC 校验，L1b 未过；冷路 CMD8 再失败，且 initCard 的 CFG 0x804f90 跨 start 残留、第二段 cmd17 退化为无响应——CFG 假设证据再加一。
- 老板指示：先做五源综合分析（b8 日志 + v1.6 源码 + 参考实现 + UniXNU 网页/文档 + 本机备份语料）再定 v1.7，不直接跳 CMD17 循环。产出 notes/58。

## 续116（2026-12-02）：五源分析（notes/58）定级——缓存陈旧为主假设，冷路翻案

- 五源分析完成（E0088/F0067）：暖读全零主假设 = CPU 缓存陈旧（强，5 源互证；NativeEmmc 引证经 Muse 独立 grep 复核）；写序/编码/交接/页异常全排除。冷路主因翻案为识别时钟过快（继承 24 MHz vs 400 kHz 窗口），v1.5 删 setClock 系连带误伤。
- 更正两处（就地带痕）：E0087/F0066 的「CMD8 无响应」（实为 RESP_ERR、卡有响应）与「CFG 残留毒化第二段」（实为卡未被选中的必然超时）。
- v1.7 改动集按证据定序（缓存维护为主项 + 禁缓存回读诊断件同启定案 HA/HB；CMD17 逐块读降为后备），进入实施。

## 续117（2026-12-02）：MesonMmc v1.7 实施完成并交付（第十九轮待跑）

- v1.7（43,878 B，sha256 57263f04204e20270c75ee47848294586d732429ca77df9c376ef20df06bf15f）按 notes/58 改动集实施：①缓存维护（文件头 extern flush_dcache64 声明仿 NativeEmmc:13；readBlocks 与窗口读路径在 prepare 后发令前 flush+dsb、complete 后 dsb+flush+dsb，仿 NativeEmmc:596-598/680-684 形态）；②禁缓存回读诊断（findLayoutOnce 在 GPT 头读后、判定前经 mapPhys kIOMapInhibitCache 回读 DMA 页打印 uncached head，仅 verbose）；③单块编码对齐主线（blocks==1 时 LENGTH=512&0x1ff=0、不置 BLOCK_MODE；归因豁免已预先声明）；④冷路恢复 setClock（新实现：源/分频仿 U-Boot config_clock，相位与 always-on 位保留继承值——相位是已否变量，只动速率）——initCard 开头 setClock(400000) + 识别后 setClock(F_MAX) 恢复；CFG 改掩码后置位（新增 RESP_TIMEOUT/RC_CC 掩码常量），识别期不置 AUTO_CLK（时钟+auto_clk 按对子归因）；⑤readBlocks 与窗口读成功路径打印 resp。
- 机械检查全过：MMC-DIAG 69（66+3 净增，逐项可数）、IODelay( = 0、flush_dcache64 = 3、括号平衡、访问器角色审计净（两处命中为定义本身）、67 个文件域符号机械死符号扫描 NONE。
- 已 SCP 交付 lingling D:\caogao\wp9\MesonMmc-v1.7.cpp 并远端验哈希合。第十九轮任务书已备（同步门含 flush 计数 3、MMC-DIAG 69）。kernel14 回来后组 b9 套件：判读序 = uncached head 先定 HA/HB、再看暖布局、再看冷路 CMD8。

## 续118（2026-12-02）：第十九轮通过（kernel14）

- v1.7 同步门四项全过、四步 rc 全 0，kernel14 产出（d4bcc523…79a4，E0089，待 Muse 回收复验）。下一步：Drive 回传 → 组 b9 套件（判读序：uncached head 定 HA/HB → 暖布局 → 冷路 CMD8@400 kHz）。
- 同日老板指派调研 twilightxnu.dev：HakiOS 血统的 tvOS 16.5 @ 小米盒子 3 代（S905X5M）单人项目，与 UniXNU 不同血统、对 S905X3 无直接可复用驱动/文档；定位为阶段 4（tvOS）的工具与经验参考、Amlogic+tvOS 可行性的外部旁证。要点已在聊天汇报，未单独立项。

## 续119（2026-12-02）：目标标尺——做得比 twilight-xnu 更好（老板定）

- 老板定调：本项目的目标是比 twilightxnu.dev 更好。对照其已证状态（tvOS 16.5 @ S905X5M、HakiOS 血统、AI 生成代码+真机取舍），「更好」的具体轴：
  1. **系统更新**：tvOS 17.6.1（XNU 10063 代）vs 其 16.5（8794 代，且因越狱窗口被锁死在旧版）。
  2. **短板清单逐项对照**：其 Doesn't work / Partially（UI 仅 1080p 渲染、主屏卡顿、蓝牙音频 150 ms 延迟、4K 限 30）是我们阶段 4 之后要逐项挑战的清单；其中属 Apple 服务端/DRM 门禁者（如 TV+/Arcade 的服务侧限制）如实标注「非移植质量可控」，不拿来充数。
  3. **工程质量**：证据编号 + 防自证清单 + 真机定级门，每项状态可核查——对照其「AI 写、作者不写代码、只真机取舍」的模式。
  4. **硬件底子**：X96max+ 4 GB RAM（其盒 2 GB）、千兆网口、光纤口。
  5. **存储走正路**：原生 MMC 驱动 + 真根卷（WP12c 在办），非 USB 镜像绕行。
- 路线不变：先 iPadOS 用户态（阶段 3），再 tvOS（阶段 4）；标尺在阶段 4 起逐项验收。

## 续120（2026-12-02）：kernel14 复验通过、b9 套件交付

- kernel14 经 Drive 回收，Muse 验原件全过（E0090）。b9 套件 58/58、内容复验全过，card-L1b-k14.img（6a6c6336…625）已交付验合；b9 任务书已发。

## 续121（2026-12-02）：b9——HA 定案、暖布局首通；FNV scratch 溢出修复（v1.7.1）

- b9（E0091）：uncached/cached 双读同为 EFI PART，flush 治愈缓存路径——HA 定案，间歇坏数据成因关闭（F0067 改判）。暖布局四读全通、两窗识别、warm layout ok：存储读全链定案（F0068）。
- 终点 data abort 系我方潜伏 bug：scratch 32 KiB 却按 64 KiB 用（FNV 读），暖路首通才暴露；GZAlloc 的 kalloc.32768 报告与源码行号互证。
- v1.7.1（84c1f5bf…ea52）单点修复：kScratchBytes=65536（alloc + 6 free 对齐），同类尺寸扫查全合，MMC-DIAG 仍 69；已交付验合。第二十轮构建 + b10 待发。

## 续122（2026-12-02）：第二十轮通过（kernel15）、b10 套件交付

- v1.7.1 同步五项全过、kernel15 产出（6341e9fc…231d，E0092）；Drive 回收复验合，b10 套件 58/58、card-L1b-k15.img（2afbd145…deb）交付验合。b10 判据：FNV 两值 + published 两行 + 桩根终点 → L1b 关闭、WP12c-1 mode 3 定级。

## 续123（2026-12-02）：L1b 通过——WP12c-1 关闭（里程碑）

- b10 四项判据全中（E0093，日志原件 Muse 逐行核对）：FNV 两值逐字合、published 两行顺序正确、桩根终点、data abort 归零。MesonMmc v1.7.1 三模式全部真机定级，原生 MMC 存储驱动完成。
- 阶段 3 剩余链：WP12c-2 跨主机复核（agent 待跑）→ 真 userdata 写卡 → WP12c-3 阶段 1（AUDIT+TRUST + 两钩子 + board.toml [root]）→ WP12c-4 Data 种子 → WP12c-5 真根首启。

## 续124（2026-12-02）：WP12c-3 阶段 1 本地实现完成（v1.8 + 旗标 + [root]）

- 消费者契约逐字核对 binding-audit 补丁全文：AUDIT 记录 + TRUST 放行，链接只需 root_authorized；volume_device 为阶段 2 消费者，本轮照 NativeEmmc 两钩并实（notes/59）。
- MesonMmc v1.8（7a07b32a…ff47f）：两钩子移植（UUID 用 E0068 实测常量、总开关 meson-mmc-root）+ isRootWindow/isTrustedWindow + 3 条 MMC-DIAG（共 72）；机械核查全过，已交付 lingling 验合。
- 设备仓库本地镜像已改：defconfig +AUDIT/TRUST、board.toml +[root] 四行（notes/53 定稿）；lingling 侧由第二十一轮任务书同步（锚点 + 自验 + 最终消费者 strings 门：native_owner_root_checkpoint / native_verified_block_root_authorized）。

## 续125（2026-12-02）：WP12c-5 设计完成（notes/60）

- 参考 gtaxllte 设备记录（同 IPSW/同 UUID、已达 launchd）定型：真卡 p2 "userdata" 247808..18573311（与 userdata.img 等长）；根选择靠 ADT root-matching（make-adt.py 原产线加 root_match_volume_uuid 重产；现 probeF ADT 无此属性已实查）；b11 保留桩盘作回退终点；args 加 meson-mmc-root=1。
- b11 判据分段：真窗发布 → root-matching 命中 → 钩子 -> 1 且无认证 panic（阶段 1 定级）→ 其后推进量另计（Data 种子 = WP12c-4、缓存 union = 阶段 2）。

## 续126（2026-12-02）：b11 用 ADT 已重产并独立验证（notes/61）

- work/b11/make_adt_b11.py（原产线变体：BOARD 加 root_match_volume_uuid + 照上游 devicetree.py:355-358 的发射块）。复现门：原生成器重跑与现行 ADT 逐字节同（82eb7743…）；独立解析器全量比对：新 ADT（13,208 B，235c9938…4144）仅多 /chosen/root-matching 一处，plist 解析值正确。
- b11 套件只剩 kernel16 依赖（载荷制作时 --adt-file 换新 ADT、args 加 meson-mmc-root=1）。

## 续127（2026-12-02）：b11 GPT 块备妥（真几何）

- 卡 TOTAL=61,081,601 块由 b9/b10 的 lastUsable 实测钉死（顺带核清 diskBlocks 的字段口径）。work/b11/b11-gpt-head.bin / b11-gpt-backup.bin 已产出并独立验 CRC + 拼卡验 p1/p2（notes/60 §5）。b11 写卡契约成形：三段落位 + 逐项读回断言。

## 续128（2026-12-02）：WP12c-4 预研（notes/62）

- Data 种子链形状摸清：fixture（OS /private/var 模板 → 32 MiB APFS）→ make-data-seed 打包 DBRDISK1 → grow 扩容；交付走载荷 data ramdisk 槽（我方 ADT 已带 RAMDisk 映射）。
- 硬约束登记：该链是 macOS 主机工具（hdiutil/diskutil），我方无 Mac；候选路线（设备侧自建 / 手工 APFS 写侧 / 借 Mac）待 b11 推进量证据出来后选型。

## 续129（2026-12-02）：第二十一轮被基线守护拦停——处置：基线修正（E0094）

- 守护分析三路：PROBE 双堵（TRUST 不认 + 缺 VerifiedRoot 归档）、SOURCE_STORAGE 暗坑（静默摘 RamBlock + 语义不符）、VIRTIO 非本机硬件。决定设备树基线修正：两道 owner-root 守护增列 MesonMmc 为合格存储（r21 镜像 446e5b99…6589），理由注释随脚本走。21b 本：只重跑 build kernel，原验收门 + RamBlock 绊线。
- 教训登记：notes/50 审计漏扫基线对新旗标的守护——防自证清单 E 区补条（新旗标启用前先 grep 基线全部守护与消费者）。

## 续130（2026-12-02）：21b 构建全通；尺寸门裁定（E0095）

- kernel16 候选 aa4347e5…2f6a，51,150,848 B（+16,384 = v1.8 钩子 lib +15,896 B 跨页界所致，归因闭合）；AUDIT/TRUST 编入由 checkpoint/hook 串计数实锤，RamBlock 绊线过。51,150,848 定为本配置新预期尺寸，批准归档。基线脚本正本在源码仓库 scripts/（树副本被同步覆盖）一并登记。

## 续131（2026-12-02）：kernel16 回收验讫；b11 套件 + 头图组装交付（E0096）

- 第二十一轮全程收官（v1.8 + AUDIT/TRUST + 基线守护修正）。b11 载荷 58/58（新 ADT、root=1 参数、桩盘回退保留）；头图（真几何 GPT + 新 uxboot）本地验毕并 SCP 送达验哈希。b11 正稿任务书已备，只等 WP12c-2 的 userdata 写源在 agent 侧就绪即可合流执行。

## 续132（2026-12-02）：b11 首轮停手——卡几何差一系我方推导错误，已更正重发（E0097）

- diskBlocks=lastUsable+1 被误读为 lastUsable，TOTAL 多算一块；agent 三源实测 61,081,600 拦下，未写卡。GPT 块/头图/任务书已按真值重制重送。另一停手项：WP12c-2 未在 lingling 跑过，执行序改为先 WP12c-2 后 b11。

## 续133（2026-12-02）：b11 通过——真根挂载 + 根认证放行（E0098/F0069）

- WP12c-2 跨主机定案（43/43、整图哈希逐字合）。b11：真 OS 窗被根匹配选中（disk3s1）、owner-root 钩子放行（-> 1）、零认证 panic，启动推进到 launchd 的 libignition，止于 preboot 点火（role 0x10 卷缺失 + libSystem 载入失败）——阶段 2 缓存挂载 + WP12c-4 Data 种子的入口，与预判分档一致。阶段 3 的存储/根卷主线至此贯通，剩用户态点火。

## 续134（2026-12-02）：WP12c-3 阶段 2 准备完成（notes/63）

- 旗标链全扫定案：CACHE_MOUNT + CACHE_STARTUP（不开 UNION——gtaxllte 达标形状是 preboot 挂载 + DYLD 环境变量，union 属其 UI 阶段未配项；DATA_MOUNT 需 BOOT_MANIFEST，属阶段 3）。本地镜像 defconfig 已加两行；第二十二轮任务书已备（kernel17，验收加 cache 三串）。b12 只换头图（userdata 已在卡上）。

## 续135（2026-12-02）：第二十二轮构建全通；验收门设计错误裁定放行（E0099）

- kernel17（阶段 2）候选 b2bcd95c…924c，51,150,848 B。唯一停点 native_owner_cache_prepare 串缺失系该函数 static 内联所致，checkpoint 全局 + DYLD 串实锤编入，裁定按原样归档。防自证清单补条：门的可观测量须先核编译后存活。

## 续136（2026-12-02）：kernel17 回收验讫；b12 套件交付（E0100）

- 第二十二轮（阶段 2）全程收官。b12 载荷 58/58、头图已送达验哈希；b12 只换头、userdata 双验哈希，判读四档（回归/缓存挂载/点火/其后停点）已写入任务书。

## 续137（2026-12-02）：b12 头图尾部重叠被写前门检出，裁定按边界写（E0101）

- Muse 套件构成缺陷：b12 头图由 b11 头图派生，尾 7 MiB 模板残留未处理，与「只换头」任务书自相矛盾；agent 全只读证据链检出并坚持。裁定只写前 126,877,696 B（GPT+p1）。任务书已更正，清单补「镜像跨度 vs 分区边界对账」条。

## 续138（2026-12-02）：b12 判读——阶段 2 挂载真机通过；v1.9 修吞吐（E0102/F0070，notes/64）

- b12 日志原件复核：SystemOS 卷 mount-complete、launchd 开始装载，阶段 2 设备验证通过；未达 ignition 系 bulk 读约 1.1 MB/s（诊断打印开销）。MesonMmc v1.9（bulk 期静默 + 计数汇总）已本地实现（implemented），待第二十三轮构建 + b13 设备验证。

## 续139（2026-12-02）：第二十三轮全通；b13 套件组装（E0103）

- kernel18（v1.9）已归档回收；b13 载荷 58/58、头图已组装（cb114e2b…a571），任务书哈希回填完毕。b13 一启判读 v1.9 吞吐与 launchd 推进。

## 续140（2026-12-02）：userdata 全量哈希门降级为抽验（老板质询）

- b13 写前门全量回读 9.38 GB 花约 10 分钟，老板问「为什么又要」。复盘：b11/b12 的全量各有具体理由，b13 的纯属惯性——已裁定：今后写前/写后只验 userdata 首 1 MiB（清单区）+ 尾抽验，启动本身的清单哈希/FNV/APFS 检查兜底；全量仅新介质首写、异常后、卡被他用后。b13 任务书已修订（写后断言同步降级，本轮写前已花的时间不追）。

## 续141（2026-12-03）：阶段 3 + WP12c-4 设计稿完成（notes/65，本地准备）

- b13 结果未出、执行待触发的前提下，提前做完阶段 3 与 WP12c-4 的本地设计：BOOT_MANIFEST 补丁全文（72 行）与 DATA_MOUNT 段（systemos-mount.patch 183–289 行）、构建脚本旗标链（411–536 行）、种子脚本五份（make-data-seed/seed-data-grow/fixture/两份 host 检查）逐字读过；gtaxllte storage 段对照（种子 8 GiB、UUID 76BACD4A…、打包 1,040,512 B）。
- 关键结论：BOOT_MANIFEST 要求 CACHE_STARTUP（已有），DATA_MOUNT 要求 BOOT_MANIFEST，且 RAM_BLOCK=1 时构建强制要求种子 UUID 环境变量；两补丁的失败形态都是 panic（清单失败 → cache_prepare EAUTH；Data 失败 → offline scratch Data mount failed），成功时均无打印行——判读只能靠挂载照常 + 推进量，不得编造“manifest ok”行。DEVELOPMENT 构建过两补丁的 #error 门；本地镜像 r21 基线扫描无额外守护（live 脚本 R24 前重扫）。
- 分轮建议：R24 只开 BOOT_MANIFEST（kernel19/b14），R25 再开 DATA_MOUNT + 种子（kernel20/b15）；种子走 make-data-seed.py（iPadOS 路），不用 macOS 版脚本；--gib 建议 8（待核稀疏 RAM 成本）、--skip-setup 待老板定；macOS 会话攒批清单已列。未产生新 E/F 编号（设计准备，无新增实测证据）。

## 续142（2026-12-03）：b13 判读——v1.9 真机验证；下一关 cache carrier（E0104/F0071，notes/67）

- b13：bulk 吞吐约 11 倍于 b12，阶段 2 复现；终点前移到 dyld 缓存卷归属检查。R24 修订为单开 CACHE_CARRIER（kernel19/b14），BOOT_MANIFEST、DATA_MOUNT 顺延 R25/R26。

## 续143（2026-12-03）：老板定三项决定；R24 任务书出

- 决定（老板原话「采取你的建议」）：(c) 分轮——R24 单开 CACHE_CARRIER，R25 BOOT_MANIFEST、R26 DATA_MOUNT 亦分轮；(a) --gib 8（notes/66 已证内存按非零页算）；(b) --skip-setup 开——notes/65 原未设默认，Muse 建议开（盒子尚无显示通路，Setup Assistant 不可达不可见，保留只会卡在看不见的界面），老板采纳建议一并定，会话前可改。

## 续144（2026-12-03）：第二十四轮全通；b14 套件交付（E0105）

- kernel19（CACHE_CARRIER）已归档回收；b14 载荷 58/58、头图送达验哈希（92c8697b…3f3c），任务书哈希回填。b14 一启判读 dyld 放行与 launchd 推进量。

## 续145（2026-12-03）：b14 判读——carrier 真机验证；v1.10 补清单钩（E0106/F0072，notes/68）

- b14：dyld 放行、launchd 跑起 boot task 序列，停在 mount-phase-1 的 boot-manifest-hash 缺失——与 BOOT_MANIFEST 设计逐字对位。本地查清第三钩缺失并实现 MesonMmc v1.10（implemented），R25 = 同步 v1.10 + 开 BOOT_MANIFEST 同轮（新钩无旗标时为死代码）。

## 续146（2026-12-03）：启动链预描第一遍（notes/69）

- 原配 j120ap ADT 与我方 ADT 全量对照：/filesystems/fstab 子树（6 条目）我方完全没有——b14 的 DT fstab 报错自此有图可依；pass 2 = Data 一族，与 DATA_MOUNT 对位。b15 后停点预判表（5 项，带置信度）已立，待真机逐项销账。字符串挖掘阴性（APFS 逐文件压缩），boot task 全表改由 fstab 地图 + 日志观察序获得。

## 续147（2026-12-03）：R25 完成（E0107），b15 套件已交付

- kernel20（v1.10 + BOOT_MANIFEST）构建归档、门全过，Drive 回收本地复算一致；b15 套件本地制成（58/58），头图 gz 已 SCP 至 lingling 并验哈希。b15 任务书哈希已补全（work/probeL1/taskbook-probeL1-b15.md）。下一步：agent 按 b15 书执行（写卡前缀 126,877,696 B、600 s 抓取），判读对照 notes/69 预判表逐项销账。

## 续148（2026-12-03）：b15 通过（E0108/F0073），预判表 5/5

- BOOT_MANIFEST 设备验证通过：第三钩见证两行、清单判据全零、phase-1/2 连续运行至 keybag；新停点 = Data 卷缺失致 /private/var 只读、系统 keybag 致命。notes/69 预判表可判 5 项全中（notes/70 销账）。下一步：R26 本地准备（DATA_MOUNT 钩子清查 + macOS 种子会话包），随后 macOS 会话 → R26 构建 → b16。

## 续149（2026-12-03）：R26 本地准备完成（notes/71）

- DATA_MOUNT 钩子清查：外部依赖全齐（RamBlock seed 函数签名合、基线 UUID 头生成与守卫在位、DATA 段不引用 MesonMmc 钩）——R26 无需新驱动版本，只缺种子与构建变量。fstab 判定不补（双源依据）。b16 预判表 6 项已立（notes/71 §4）。macOS 种子会话包已成文（work/wp12c/taskbook-macos-seed-session.md），工具包 data-seed-tools.zip（d98c6291…）已送达 lingling D:\caogao\wp9 并验哈希。下一步：老板定 macOS 会话时间 → 种子 → R26 构建（书内含宿主预检脚本步）→ b16。

## 续150（2026-12-03）：macOS 种子会话包 v2（详细版）

- 会话包按老板要求重写为详细版（work/wp12c/taskbook-macos-seed-session.md）：环境检查（含 CLT 分支）、OSMNT 认准命令、种子成败判据与失败处置、UUID 读回、双路回传、Windows 衔接、异常速查俱全。IPSW 文件名/大小经 SSH 只读核实钉死。**更正**：v1 的 UUID 读回写法有误（packed_ramdisk.inspect 只给哈希），v2 改为 regions 展开 + diskutil 路线，notes/71 §3 已同步更正。

## 续151（2026-12-03）：WP12c-4 种子完成（E0109），R26 任务书出

- 种子 data.dbr 制成并双实现互证（diskutil 读数 vs Muse 展开+APFS 扫描）：Data 卷 UUID 64C39613-5089-4773-814D-D29709CA3200，逻辑 8 GiB，sha256 b8bfae43…7628。R26 = defconfig 开 DATA_MOUNT + 构建环境喂 XNU_OWNER_DATA_VOLUME_UUID + 宿主预检脚本先行；产物门新增 owner-data-volume.h 内容断言（防 UUID 未落地）。b16 套件待 kernel21：data.img 槽换真种子（针 b8bfae43…）。

## 续152（2026-12-03）：R26 预检停轮，脚本桩已修复并本地验过（E0110）

- 停因：预检脚本测试桩落后于 kern_exec.c（缺 user_addr_t typedef + gpu/staged 两 prepare 桩），与 DATA_MOUNT 本身无关。修复版（agent 原文件 +3 行）已本地替身跑通 9/9 并送达 lingling。续轮指令已出：换脚本（两副本验哈希）→ 重跑预检 → status → build（带 UUID export）→ 头断言 → 门 → 归档；defconfig/tree 不重做。

## 续153（2026-12-03）：R26 完成（E0111），b16 套件已交付

- kernel21（DATA_MOUNT + 种子 UUID）构建归档、头文件断言与全门通过，Drive 回收复算一致；预检修复在真树亦 PASS（替身结论成立）。b16 套件本地制成（58/58，data.img 换真种子），头图 gz 已送达 lingling 验哈希；b16 任务书已出（判读对 notes/71 §4 预判表）。下一步：agent 执行 b16。

## 续154（2026-12-03）：b16 loader 拒绝已定位（E0112/F0074），b17 套件已交付

- b16 停在 DarwinBoot 的 Bad Buffer Size：种子按展开尺寸记账爆窗，内核未起，DATA_MOUNT 未获证据。根因 = ADT 槽名仍是 stub 时代的 RAMDisk，打包形态须 PackedRAMDisk（三方契约见 notes/72）。修复纯套件侧：生成器加 packed 参数（默认路径回归逐字不变），新 ADT 与旧 ADT 解析对 diff 仅槽名一处；校验器断言翻转；58/58。b17 头图 gz 已送达 lingling 验哈希，任务书已出（判读第 1–2 项为 loader 放行 + NRB packed 见证，其后承 b16 的 DATA_MOUNT 判据组）。下一步：agent 执行 b17；notes/71 §4 预判表随 b17 一并销账。

## 续155（2026-12-03）：b17 结果（E0113/F0075），b18 定性检验已备

- b17：loader 修复与 packed 路径真机通过；DATA_MOUNT 挂载半段通过（disk5s1 目标 UUID mount-complete）；新停点在 dyld 缓存流式读中途（launchd 前），机制未核，定位见 notes/73。预判表第 1 项命中、2–6 项未到达不判。下一步：b18 同镜像延长采集（静默 300 s/上限 900 s）做确定性检验，任务书已出。

## 续156（2026-12-03）：b18 结果（E0114/F0076），缩容修复已备

- b18：b17 静默未复现，启动越过 launchd 到 persona 阶段；Data 写路径根因定位（>2 GiB 种子无持久 store 则写拒绝，notes/74）。预判表终局 5/6 命中（#2 keybag 归属错）。修复：macOS 缩容会话书 v3 + shrink-data-seed.py 已备（本地守卫测试通过），种子 8→2 GiB、UUID 不变、kernel21 不重建；其后 b19 纯套件轮。持久 store 立项 WP12c-5（待后）。

## 续157（2026-12-03）：种子缩容完成（E0115），b19 已交付

- macOS 缩容会话一次成功：2 GiB 种子（8b88ad37…）双路独立复核（diskutil + Muse APFS 扫描器）UUID/容量/内容全合；会话书的工具布局路径缺陷已记录（根应为 data-seed-tools/）。b19 套件 58/58、头图已送达验哈希，任务书已出：核心判据 = device is not ready 归零、keybag 建 bag、persona 越过 ID:100。

## 续158（2026-12-03）：b19 结果（E0116），b20 重跑已备

- b19：2 GiB 种子三段成立（packed/capacity/挂载/hello），停在 fsck 窗口内（bulk 21504），写路径判据未到达。停顿模式 packed 时代 3 轮 2 停，机制两说未核（notes/75）。任务书 bytes 笔误已更正（0x1180C0）。下一步：b20 同镜像零变量重跑定性；其后 R27 加观测（MMC 在途看门狗 + NRB 打印扩容），设计待 b20 回报定稿。

## 续159（2026-12-03）：b20 写路径全通（E0117/F0077）；keybag 旁路查明，b21 已交付（E0118）

- b20：fsck 越过、bulk 48128、40 任务至 tzinit + Cache sent；写判据全通、persona 完成——2 GiB 稀疏写路径 device-verified，WP12c Data 写问题关闭。唯一余项 keybag：上游 probe-keybag-bypass.py 给出 `-apfs_shared_datavolume` 允许名单旁路（无 SEP 设备正解）。b21 套件已备（单变量 args，58/58）并交付 lingling 验哈希，待执行。

## 续160（2026-12-03）：更正续159/E0118 的交付状态

- 续159 记 b21 gz「已交付验哈希」有误：SCP 三度断管失败（整传两次、分卷首卷一次），远端仅 1,277,952 B 残件，孤儿 scp 进程已清。gz 改走聊天附件由老板手动落盘 `D:\caogao\wp9\`，以任务书内 sha256 `f4085641…` 为验收。教训重申：传输以远端哈希回读为唯一送达判据，未见回读不得记「已交付」。

## 续161（2026-12-03）：b21 keybag 旁路成立（E0119/F0078）；停顿第三例，R27 观测构建定为下一步

- b21：MKB bootarg=1、DONE MKB_INIT、FATAL=0——keybag 关闭，全序其余复现。但静默停顿第三例（bulk 30720，后段任务窗口），停点迁移不绑任务，主嫌疑为 MMC 读在途不完成。重跑通过率约 1/4，不再碰运气：R27 做 MesonMmc v1.11 看门狗（在途年龄/块地址/寄存器快照+心跳），其诊断启动兼作合并验证。日志完备性评估见 notes/77（采集侧完整、诊断侧三盲区）。

## 续162（2026-12-03）：R27 看门狗 v1.11 已备（notes/78）

- 读码纠正前提：MesonMmc 全轮询、无中断在途请求；静默悬挂只可能在锁等待/writeBytes/上层停发三处。v1.11 纯观测（stage 打点×7 + 5 秒看门狗心跳，MMC-DIAG 74→76，diff 纯增行，本地机械验收过；本地未编译——无 IOKit 头，编译验证在构建轮）。v1.11 sha256 cdfe558d…，任务书已出，待转发构建 kernel22。

## 续163（2026-12-03）：R27 停于一处编译错误（E0120），v1.11.1 修正已备

- 错误：mach_timebase_info 在本树为引用形参、不编译（其余全过）；任务书源路径亦有一处错误（真源为同级 MesonMmc-x96maxplus，执行方按 local.toml 纠正并完成替换）。v1.11.1 改用 absolutetime_to_nanoseconds（diff 5 行），R27b 书已出。教训：无本地头文件时优先用已包含头里的 API 面。

## 续164（2026-12-03）：R27b 成功（E0121），b22 套件已交付

- kernel22（v1.11.1 看门狗）构建全门 PASS、归档验真；Muse 经 Drive 收件验哈希。b22 套件 58/58 已备，gz 经聊天附件交付（SCP 仍不通），任务书已出：诊断启动兼合并验证（keybag 旁路 + 全序）。

## 续165（2026-12-03）：b22 改为 lingling 本地生产（原位换核脚本已本地证明）

- 老板提议卡图在 lingling 生产：kernel22 本就在 lingling、与 kernel21 同尺寸、args 与 b21 相同，故写了 make_b22_head.py 做三层嵌套原位替换（head→UXBOOT.IMG→payload→kernel.macho + boot 头 SHA-1 id 重算）。Muse 侧同输入实跑：六件提取哈希全对、pyfatfs 独立复核一致、差异字节仅在内核数据与 20 B 头 id；产物 head sha256 cdb46d68…（agent 侧验收锚）。任务书已出（生产硬停段 + 写卡 + 诊断启动一段式）。

## 续166（2026-12-03）：提速四条入清单；Cache sent 之后形态更正

- 老板指示开发提速、以分析换轮次。四条已入防自证清单：API 形参先查本地头、产物默认 lingling 本地生产、等待期并行备下两轮、一轮多问并书。
- 更正本晚口头数：b20 的 Cache sent 在日志行 1590（bulk 32768），其后仅 17 行、续读 15,360 次/146,608 块（约 75 MB）后静默——先前"约 130 万块"系误用报告行号，已更正。Cache sent 后串口基本无用户态日志，该段形态（正常静默 vs 同类停顿）由 b22 看门狗判别。上游 check-provisioned-data.py 的会话里程碑（uid 501 会话/默认用户/前台用户）在 b21 日志已见，下阶段前沿与上游资格边界同点：SpringBoard/backboardd 未观测。

## 续167（2026-12-03）：b22 历轮最远（E0122）；看门狗零行，v1.11.2 三判别已备

- b22：本地生产全过、全序至 Early boot complete（54 任务）。看门狗零行异常（启动块已证执行、创建已证成功、复读无哑火点，机制未核）。v1.11.2（a031cab5…，MMC-DIAG 78）加入口/门值/stage 捎带三判别，R28 一段式书已出（构建→生产→启动）。

## 续168（2026-12-03）：R28 构建段完成（E0123）；b23 生产钉值已算

- kernel23 归档（df379cd9…），构建改走本地 IPSW 离线复现（CDN 短读教训）。b23 本地生产已由 Muse 以同脚本预跑：head 364bb174…、uxboot 4c72d8cc…，六件全 OK；b23 书已出。agent 三建议处置：读路径节流心跳采纳为 v1.11.3 预案（若 b23 线程仍哑）；GOP 显示列为停顿问题关闭后的下一分水岭；UNIXNU_IPSW 固化请 agent 在本地环境落实并在报告中注明。

## 续169（2026-12-03）：b23 登记（E0124）；应老板要求整理交接

- b23：三判锁定线程入口已执行、IOSleep 首圈未返回；stage 捎带证正常（w1s=4 为采样点产物）；全序历轮最远 bulk 52224。v1.11.3 预案改 thread_call 心跳。
- 老板决定将开发交由其它 AI 接手。交接文档 `HANDOVER.md` 已立于项目根：现状、定数、卡点全证据、v1.11.3 预案、工作规矩、文件地图、未核清单俱全；项目记录（PORTING-RECORD 至本续、EVIDENCE 至 E0124、notes 至 79）即完整档案。

## 续170（2026-12-03）：HANDOVER 扩写

- 应老板要求，HANDOVER.md 补全两台机器清单（VM 侧实测清单；lingling 侧据历轮报告与只读核查整理并注明依据）与一轮操作手册。

## 续171（2026-12-04）：接手 agent 首轮回报（E0125）；R29 文档包已发

- lingling 侧新 agent 接手执行侧，验哈希与 HANDOVER 全吻合（并核出 wp9-说明.txt 在 D:\caogao\ 根，已更正 HANDOVER）。其源码追踪证 IOSleep 走 deadline 阻塞路径、唤醒未发生（E0125），统一假设串起三处谜团；已弃 Muse 的 thread_call 预案（同依赖唤醒），改汇总行捎带 abs/cntv/tval/tmr 计时器证据，kernel24 在编。Muse 侧三问已答（stats_row 无调用者、计数器本身无条件计数；notes/77/78 未考虑 deadline 支；换核脚本自包含），所索文档打包 r29-docs.zip 发出。

## 续172（2026-12-04）：b24 直读推翻"中断在投递"（E0126）；信息包 notes/81 发出

- b24：tmr 恒 0、abs/cntv 推进约 5.05e9 tick——PPI 27 在 XNU 阶段从未投递，无定时器中断成为停顿总根因的最强形态。notes/80 §2(a) 已就地更正（原推论作废，留痕）。应老板要求整理 notes/81 真实信息包（探针 J 推论的成色、gic_boot/irq 全局精确语义、CNTV_CTL 判读表、注册脆弱史）并附探针 J 原始日志，随消息发 agent。

## 续173（2026-12-04）：notes/81 解码更正（agent 指出，源码证实）

- gic_boot[0]/[1] 寄存器名原稿标反：0x80=IGROUPR0、0x100=ISENABLER0，PPI 27 使能位在 [1] bit27。证据：ArmCpu.cpp 第 32 行声明注释、546/552 行写点注释。notes/81 §3 已就地更正留痕。agent 的 v1.11.4 字段集（daif/cntv_ctl/活读三项/boot[0..7]/irq_id/phase/ipi/spi_unhandled）与 UEFI 退场静态核查计划已悉，kernel25 哈希与日志待回。

## 续174（2026-12-04）：UEFI 退场定数关闭未核项（E0127）；gic_sample 契约入档

- agent 静态核出 XNU 入口 GIC 为全关态（UEFI 退场清理），ArmCpu 初始化完整性成硬前提；fiq_context_init 只置 CNTV ENABLE，ENABLE=0 支降权。活读改走 ArmCpu 新增 armcpu_gic_sample 弱引用契约（notes/81 §7）。单核未开 SMP，DAIF/PPI 每 CPU 项本轮不干扰。

## 续175（2026-12-04）：kernel25 登记（E0128）；payload 扩链裁定

- kernel25（51,179,520 B / 87a66676…）跨尺寸台阶，原位换核拒收。Muse 独立复测 payload 几何与 agent 测量逐项吻合（kernel 链现全连续一处更正）。裁定扩链为正路，验收门：双 FAT 同写、六件提取验、Muse 以 Drive 回传的 kernel25 独立同产比对 head 哈希一致后才写卡。空闲预算 488 簇（约 1.9 MiB）内后续内核增长沿用此法，耗尽再议。

## 续176（2026-12-04）：GitHub 私有仓库导出已备

- 应老板要求备 GitHub 导出（私有）：staging 于 Muse VM `~/workspace/github-export/x96maxplus-transplant-appletv/`，393 文件 / 仓库 11 MB（bundle 1.3 MB），含全部文档记录、自研源码与脚本、串口日志；IPSW/内核/卡图/种子/备份与上游克隆排除，个人标识 1 文件已脱敏（正本未动）。首提交 adca9a0。待老板在 GitHub 建空私有仓后推送（bundle 随聊天交付，lingling 侧三命令可推）。

## 续177（2026-12-04）：b25/b26 不对称数据登记（E0129）；b27 探针审改已发

- 写/回读不对称（CTLR×2 与 IGROUPR 被弃、ISENABLER/PMR 落地）与安全敏感度精确相关，(a) 安全态过滤为最合机制；XNU=NS EL1 定数已答。b27 探针经 Muse 审改（补 CTLR 探针值 1、HPPIR 写后复读、IIDR 基线）后待行。kernel26 哈希 3ec45e0e…已登记（E0129 附记：agent 报告值，Muse 未验原件）。

## 续178（2026-12-04）：GitHub 私有仓库已推送

- 老板经设备码授权（账号 Suchyielo），Muse 在 VM 侧完成：私有仓库 https://github.com/Suchyielo/x96maxplus-transplant 已建并推送 main（首提交 adca9a0），visibility=PRIVATE 经 API 复核。
