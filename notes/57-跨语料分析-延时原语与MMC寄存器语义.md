# notes/57 跨语料分析：延时原语为何不返回（F0065）+ SD_EMMC 寄存器权威语义

> 用途：为 F0065（延时原语挂死）找机制解释、为 F0064 的 STATUS 解读找
> 独立于主线驱动的第二权威来源；并盘点本项目全部参考语料的覆盖状态，
> 供后续每轮任务书的「参考资料」引用。日期：2026-12-02。

## 已读范围（本轮）

- `~/workspace/tvbox/src/UniXNU/docs/porting/ufs.md` 第 80–120 行（Findings 段）；
- `~/workspace/tvbox/src/UniXNU/drivers/ArmCpu/ArmCpu.cpp` 第 99–110、300–345、
  560–580、605–675 行段 + 全文 grep（latency/IOSleep/timer）；
- 本项目分叉 `src/ArmCpu-x96maxplus/ArmCpu.cpp` 第 99–103、560–620 行段 +
  grep（armcpu-idle-latency-us/powergate_latency，命中 :679/:722/:777）；
- `work/wp12c/refs/ShengUfs/CompletionWait.h` 第 1–30 行；同目录 grep wfe；
- UniXNU 树 grep：IODelay/IOSleep/PE_delay（drivers/unixnu/scripts/profiles/
  patches/examples/templates/kits 全域）、docs/porting 全域 grep（timer/latency）；
- 本项目组件 grep：RamBlock-x96maxplus（IODelay/IOSleep 命中 0）、
  UniXNU-s905x3-common、UniXNU-x96maxplus（无命中）；
- 套件实测 boot-args：`work/probeL1build/make_payload_l1b.py:43`
  `args = "-v serial=3 debug=0x14e meson-mmc=3"`；
- LOS 备份侧：`tvbox/work/LOS24BF/03-内核与DTB/kernel-version.txt`、
  `config.txt` grep（ARCH_TIMER/CLOCKSOURCE/HIGH_RES）；
- 网页：Amlogic 厂商 U-Boot 头文件 cpu_sdio.h（gxtvbb 世代）全文读
  STATUS/CLOCK/CFG/IRQ_EN/START 结构（URL 见 §2）；主线 meson-gx-mmc.c
  多个公开镜像的寄存器定义段；S905X3 TRM 公开检索（两轮，无果，见 §2）。

未读/不在本地：xnu 本体源码（pexpert/IOLib 的延时实现）——构建时才在
lingling 拉取，本机无副本；本轮机制结论因此只建立在 UniXNU 层与
ShengUfs 的一手注释上，xnu 层标未核。

## 1. 问题一：IODelay 为何不返回

### 1.1 结论级（代码证据链，五环闭合）

**机制：IODelay 在「可阻塞线程上下文 + CPU 未登记 idle exit latency」
时不是自旋，而是把线程阻塞到一个定时器唤醒上；本项目恰好全程处于
这个配置。** 证据链：

1. 参考驱动 ShengUfs 的等待头文件把机制写得最直白
   （`work/wp12c/refs/ShengUfs/CompletionWait.h:5-13`）：其 Paced 模式
   「pause with IODelay(2)… **XNU blocks such a delay on a timer unless
   the CPU registered an idle exit latency above it
   (ml_delay_should_spin)**, so each pause then lasts a timer wakeup」；
   并且「with interrupts masked or with preemption disabled… pauses
   with IODelay, **which spins in those contexts**」——即同一原语在
   不可阻塞上下文自旋、在可阻塞上下文阻塞，行为由上下文决定。
   ShengUfs 默认模式（Spin）刻意不用 IODelay 做轮询间暂停，改用 WFE
   （`NativeUfs.cpp:1057` `__builtin_arm_wfe()`；CompletionWait.h:7
   注明 WFE 由计数器事件流在约 1 µs 内结束）。
2. UniXNU 官方 porting 文档复述同一结论
   （`docs/porting/ufs.md:100-104`）：「Poll without blocking. IODelay
   between polls **blocks on a timer when the cores register no idle
   exit latency**, and each such pause costs about 30 to 37
   microseconds」；ShengUfs 因此以 WFE 等待，「keeps IODelay where it
   cannot sleep (interrupts masked, preemption off, panic path)」。
3. latency 的登记点在 ArmCpu：启动参数 `armcpu-idle-latency-us`
   （上游 `drivers/ArmCpu/ArmCpu.cpp:99-104` 注释 + `:569-571` 解析 +
   `:613/:668` 写入 `info.powergate_latency`）。注释原文：「0, the
   default, registers no latency: **every delay of a thread blocks**
   and a timer is taken as late as the core takes to leave idle.」
   本项目分叉同构（`src/ArmCpu-x96maxplus/ArmCpu.cpp:99-103` 注释、
   `:679` 解析、`:722/:777` 登记）——分叉没有删这套机制，只是从没
   有人给它喂参数。
4. 本项目实测 boot-args 里**没有** armcpu-idle-latency-us
   （`work/probeL1build/make_payload_l1b.py:43`，L1a 同串仅模式位
   不同）→ gIdleLatencyNs = 0 → 每一次线程延时都走阻塞路径。
   这与全部真机现象相容：MesonMmc 的 start 上下文是可阻塞的线程
   上下文（IOKit 匹配线程），于是 settle 的 5 ms「延时」变成一次
   无限期的定时器睡眠。
5. 定时器本身由 ArmCpu 的 boot nub 独家启用
   （`drivers/ArmCpu/ArmCpu.cpp:321` 注释：「IOSleep needs the timer
   that only the boot nub enables」；定时器中断处理接 rtclock_intr，
   同文件 :13-15、:636）——唤醒链多一环单点依赖。

**其他组件的延时使用记录（本项目内）**：MesonMmc 是本项目唯一在真机
上调用过 IODelay 的组件；RamBlock 源码 IODelay/IOSleep 命中 0；
s905x3-common 与设备仓无命中；DarwinBoot 运行于 UEFI 上下文（XNU
原语尚不存在，不适用）。上游树内确有在用例（Adreno740 的
IODelay/IOSleep、VirtioMmioBlock 的 IODelay(1)——
`drivers/VirtioMmioBlock/NativeVirtioBlock.cpp:165,481`），但都是
其他平台/设备的驱动，未在本盒验证过，不构成「本盒可用」的证据。

**备份侧旁证**：盒子原 LOS 系统（Linux 4.9.337，
`LOS24BF/03-内核与DTB/kernel-version.txt`）的内核配置
`CONFIG_ARM_ARCH_TIMER=y`、`CONFIG_ARM_ARCH_TIMER_EVTSTREAM=y`、
`CONFIG_HIGH_RES_TIMERS=y`（config.txt grep）——架构定时器在本盒
硬件上是正常工作的时钟源/事件流来源；F0065 的问题在 XNU 侧延迟
路径的软件契约（阻塞+唤醒链），不在硬件定时器本身。

### 1.2 假设级（阻塞后为何永不唤醒——未定，缺判别证据）

5 ms 的阻塞睡了 135 s 仍不醒，说明唤醒没有送达。候选两条，均标
**假设**：

- H1：MesonMmc start 运行时点，ArmCpu boot nub 尚未启用/登记
  rtclock 定时器（或截止期编程路径在 GICv2 分叉下未通），阻塞线程
  的截止期从未被编程，中断自然不会来。缺：启动时序证据（MesonMmc
  start 与 ArmCpu 定时器启用的先后）、rtclock 截止期是否被编程的
  观测点。
- H2：定时器中断能来，但被阻塞线程所在的核/上下文不接受这次唤醒
  （如该核未退出 idle 的路径与 GICv2 CPU 接口配置有关）。缺：
  ArmCpu 统计行（armcpu_stats_row 的 timer late / taken 计数）在
  挂死现场的读数。

**判别实验（廉价，建议并入下一轮真机）**：给 boot-args 加
`armcpu-idle-latency-us=10000`（>4000000 会被钳到 4 s，见上游
:571）——延时将改走自旋路径（ml_delay_should_spin），若 v1.5.2
的 settled 打印随即出现，机制即被端到端证实，且顺带给出一条
「不改驱动也能让延时可用」的配置级缓解。注意这与 v1.6 的
spinPause 是两条独立路线：spinPause 是驱动内自足方案（已定），
boot-arg 实验是机制确证（归因用），互不替代。

### 1.3 UniXNU docs 对 timer/delay 的说明盘点

实质内容只有三处：ufs.md 的 Findings（上引）、`docs/porting/
soc-support.md:9`（移植清单里要求记录 timers，仅一行）、
`docs/porting/drivers.md:39,74`（分层表与所有权要求，无延时语义）。
bring-up/steps 等其余 porting 文档 grep 无延时语义条目。真正的
语义权威在代码注释里（ArmCpu.cpp 与 ShengUfs CompletionWait.h），
不在文档里——后续引用应直接引这两处代码。

## 2. 问题二：SD_EMMC 寄存器权威语义

### 2.1 TRM 原文：未核（如实）

两轮公开检索（「S905X3 TRM SD_EMMC」「S905X3 Technical Reference
Manual PDF」）未找到 S905X3/SM1 世代的 TRM 原文：Amlogic TRM 不
公开发布（NDA）；公开可得的只有旧 S905（GXBB 世代）的 Datasheet
（非 TRM、无寄存器章细节可引）与各厂商产品简报。故 TRM 一级
**未核**，以下用次优权威，且是两个独立来源互相印证。

### 2.2 次优权威一：Amlogic 厂商自己的寄存器头文件

Amlogic 官方 U-Boot（2015，Amlogic 版权）`arch/arm/include/asm/
arch-gxtvbb/cpu_sdio.h` 给出 `struct sd_emmc_status` /
`sd_emmc_clock` / `sd_emmc_config` / `sd_emmc_irq_en` 的逐位定义
与注释——厂商一手语义，世代为 GX（与 SM1 同族、寄存器布局沿用，
主线驱动亦以同一布局覆盖到 SM1）。出处：
https://third-party-mirror.googlesource.com/u-boot/+/d2ca328c830fdaaee9a85b77b343450bde0c587e/arch/arm/include/asm/arch-gxtvbb/cpu_sdio.h?autodive=0%2F
（本轮全文读其寄存器结构段；同文件另有 txlx 世代镜像，STATUS 低
16 位定义相同。）

### 2.3 与主线 meson-gx-mmc 的逐项对照（STATUS）

主线出处（任一镜像内容相同）：
https://android.googlesource.com/kernel/common.git/+/29fe1bd01b99714f3136f922230a643c2742cda9/drivers/mmc/host/meson-gx-mmc.c
本地副本：`work/wp12c/refs/meson-gx-mmc.c`（notes/55 已全读）。

| 位 | 厂商头文件（cpu_sdio.h） | 主线（meson-gx-mmc.c） | 一致性 |
|---|---|---|---|
| [7:0] | rxd_err：每线 RX 数据 CRC 错误 | IRQ_RXD_ERR GENMASK(7,0) | 一致 |
| [8] | txd_err：TX 数据 CRC 错误 | IRQ_TXD_ERR BIT(8) | 一致 |
| [9] | desc_err：控制器未持有描述符 | IRQ_DESC_ERR BIT(9) | 一致 |
| [10] | resp_err：响应 CRC 错误 | IRQ_RESP_ERR BIT(10) | 一致 |
| [11] | resp_timeout：响应超时 | IRQ_RESP_TIMEOUT BIT(11) | 一致 |
| [12] | desc_timeout：描述符执行超时 | IRQ_DESC_TIMEOUT BIT(12) | 一致 |
| [13] | end_of_chain：链结束（正常 IRQ） | IRQ_END_OF_CHAIN BIT(13) | 一致 |
| [14] | desc_irq：描述符请求 IRQ | IRQ_RESP_STATUS BIT(14)（命名不同：主线按其在响应完成时的用途命名） | 位同、名异 |
| [15] | irq_sdio：DAT[1] SDIO 中断 | IRQ_SDIO BIT(15) | 一致 |
| [23:16] | dat_i：输入数据信号电平 | STATUS_DATI GENMASK(23,16) | 一致 |
| [24] | cmd_i：输入响应（CMD 线）信号 | 主线未命名 | 厂商独有命名 |
| [25] | ds：输入数据选通 | 主线未命名 | 厂商独有命名 |
| [30:28] | bus_fsm：BUS 状态机（厂商结构注 [30:28]） | STATUS_DESC_BUSY BIT(30)（主线只取一位作忙判据） | 命名/粒度分歧 |
| [31] | desc_wr_rdy：描述符写回完成 | STATUS_BUSY BIT(31) | 命名分歧 |

分歧只在高位（28–31）的命名与粒度，低 28 位逐位一致。对本案的
影响：见下节解码——两种读法下结论相同。

### 2.4 0x1ff2000 的逐位解码（双来源印证后）

0x1ff2000 置位集合 = {13, 16–24}。逐位：

- bit13 end_of_chain = 1：命令链正常结束；
- bits[7:0] rxd_err = 0、[8] txd_err = 0、[9] desc_err = 0、
  [10] resp_err = 0、[11] resp_timeout = 0、[12] desc_timeout = 0：
  **全部错误位为 0**；
- bits[23:16] dat_i = 0xff：8 条数据线全高（空闲电平）；
- bit24 cmd_i = 1：CMD 线高（空闲）；
- bit25 ds = 0；bits[30:28] bus_fsm = 0（厂商读法）/ DESC_BUSY
  (30) = 0（主线读法）；bit31 = 0（厂商 desc_wr_rdy 未置 / 主线
  BUSY 未置）——两种读法都指向控制器空闲。

**结论：0x1ff2000 = 「链正常结束 + 零错误 + 总线全空闲」，是
干净完成。** F0064 的解读原先只靠主线头文件一个来源，现经
Amlogic 厂商头文件独立印证，可升级为双来源定案。数据错误发生
在完成信号干净的前提下——问题在数据通路本身的定性不变。

### 2.5 附带解码：继承时钟/配置（厂商结构）

- snapshot clock=0x10000259 按厂商 sd_emmc_clock 结构：div=25
  [5:0]、src=2（MPLL）[7:6]、core_phase=2（180°）[9:8]、
  tx_phase=0、rx_phase=0、always_on=1 [24]。与主线 clk_init 的
  固定 CO=180/TX=0/RX=0（notes/55 引 meson-gx-mmc.c:449-451）
  一致——继承相位与本板工作内核（Linux）的选择相同，notes/55
  「相位不动」的判断再获一证。
- snapshot cfg=0x4791 按厂商 sd_emmc_config 结构：bus_width=1
  （4 线）、bl_len=9（512 B）、resp_timeout=7、rc_cc=4，其余
  功能位 0——与 MesonMmc 的工作假设（4 线、512 B 块）相符。

### 2.6 次优权威二（仅作旁证）

内核 binding 文档 `Documentation/devicetree/bindings/mmc/
amlogic,meson-gx-mmc.yaml` 只定义时钟/相位等 DT 属性，不给寄存器
位语义，本轮未用作位定义出处。U-Boot 主线版 meson_gx_mmc.h
（本地 refs）与主线 Linux 同源，不算独立来源，未重复引用。

## 3. 语料覆盖图（2026-12-02 盘点）

| 语料 | 位置 | 体量 | 已读状态（依据） | 能回答哪类问题 |
|---|---|---|---|---|
| UniXNU 网站 | https://unixnu.com（porting/concepts/reference/xnu/building 等页） | 在线，页数未计 | **部分**：notes/41 按 WP12b 相关主题读过网页与文档；各组件 AGENTS.md 指定的目录/移植/预链接页按需读 | 上游的规范性说法：设备仓规范、ADT 规范、组件目录、补丁参考、构建/bring-up 流程 |
| UniXNU 仓库 | `~/workspace/tvbox/src/UniXNU/` | 89 MB；docs/ 共 1380 篇 md（绝大部分是 docs/devices 用户设备报告） | **部分（点读深）**：docs/porting 核心篇、drivers/ArmCpu、ShengUfs 相关、profiles/arch 补丁系列按任务全读过对应段；docs/devices 仅读过 sheng/alioth 等个别页 | 实现语义的最终出处：驱动代码、补丁、组件接线、设备仓实例；延时/定时器语义在 ArmCpu.cpp 与 ufs.md |
| transplant 项目 notes | `~/workspace/X96max+-transplant-appletv/notes/` | 57 篇（01–57） | **部分**：按名查读制（项目规则 5）；核心篇 46/47/48/50/54/55/56/57 全读，其余按主题命中时读 | 本项目全部设计、判读、定数与纠错痕迹；任何历史结论的出处 |
| tvbox 项目 notes/evidence/findings | `~/workspace/tvbox/notes/`（11 篇）、`evidence/EVIDENCE.md`、`findings/FINDINGS.md` | notes 11 篇；evidence 124 KB、findings 76 KB | **索引全量在用**（每轮登记+按号查阅）；tvbox notes 部分读 | 证据编号体系（E####/F####）的注册表；盒子基础事实（串口、备份、硬件清点） |
| 盒子硬件资料：DTB 三副本 | LOS 资源包 DTB、CE_FLASH `losdtb.img`、CE_FLASH `device_trees/sm1_s905x3_4g_1gbit.dtb`（均在 bf01-extract 内） | 每副本 ≈94.5 KB | **全读对照毕**（notes/52/E0074：三副本 sd 节点逐项核对） | 板级事实：寄存器基址、中断号、时钟/相位属性、引脚复用——XNU 侧 ADT/DTS 的 ground truth |
| 盒子硬件资料：TRM | 公开渠道 | — | **未核**：S905X3/SM1 TRM 不公开发布，本轮两轮检索无果（§2.1） | （缺位）寄存器位语义的一级权威；现由厂商头文件+主线双来源替代 |
| 备份一：LOS（bf） | `~/workspace/tvbox/work/bf01-extract/`（源 rar 在 tvbox/bf/） | 已解出 541 MB（boot/bootloader/dtbo/CE_FLASH 等） | **部分挖掘**：启动链与 MMC 专项已挖（notes/52）；内核 config/version 已读；内核本体未做子系统级深挖 | 厂商 U-Boot 版本与行为、本板能跑的内核配置、DTB 来源、回滚系统事实 |
| 备份二：Slimbox | `~/workspace/tvbox/bf-slimbox-coreelec/x96-backup-full.rar` | 1,101,090,194 B（≈1.03 GiB） | **未开**：从未解包 | 购买时原厂 Android 9 系统：厂商内核的 Amlogic 自家 MMC 驱动行为、原厂 DTB/env——MMC 线的最后一口矿 |
| 备份三：CoreELEC（CE_FLASH） | bf01-extract 内 `CE_FLASH.img` | 512 MB | **部分**：文件集已清点（E0007/F0005）、losdtb 已比对；其内核未独立深挖 | 另一套在本板验证过的 Linux（主线 meson-gx-mmc）配置与 DTB |
| fxjl 用户文档 | `~/workspace/tvbox/work/fxjl-docs/`（用户 PC `D:\opoocode\X96max+\fxjl\` 的副本） | 224 KB，14 篇过程文档 | **全读**（E0015，2026-11-29） | 用户本人移植 LOS 的全过程记录：启动链实测、UART SOP、工具链——本项目启动链结论的来源 |
| wp12c/refs 五件 | `work/wp12c/refs/`（NativeEmmc、NativeUfs-alioth、ShengUfs、meson-gx-mmc.c、meson_gx_mmc.h、meson_gx_mmc_uboot.c） | 六个条目（三个组件仓 + 三个文件） | **全读（按组件）**：NativeEmmc.cpp 与 meson-gx-mmc.c 全文（notes/55）；ShengUfs 布局/等待/发布相关全文（notes/46/47/55/57）；NativeUfs-alioth 设计期读 | 存储驱动的参考实现语义：读纪律、完成判据、清单格式、发布顺序、等待策略 |
| xnu 本体源码 | 构建时拉取（lingling 侧），本机无副本 | xnu-10063.141.1 | **未读（不在本地）** | pexpert/IOLib 延时实现、bsd_init 等内核本体语义；需要时从 lingling 侧取或让本地 agent 查 |

### 标为「未开/未读」的大项（汇总）

1. **Slimbox 备份未解包**（1.03 GiB rar）——厂商内核 MMC 驱动行为未挖；
2. **xnu 本体源码不在本地**——pexpert 延时实现未读（问题一的机制结论
   因此止步于 UniXNU 层 + ShengUfs 注释，xnu 层标未核）；
3. **S905X3 TRM 无公开本**——寄存器语义以厂商头文件 + 主线双来源替代；
4. **UniXNU docs/devices 1300+ 篇未读**——仅在需要同类设备先例时按名查；
5. **UniXNU 网站未系统通读**——仅 notes/41 按主题点读；
6. **LOS/CoreELEC 内核本体未做子系统级深挖**——目前只到 strings/config/
   文件集层；时间子系统深挖（问题一旁证）与 MMC 驱动行为（notes/52 已
   做 strings 级）如需推进需专门立项。

## 4. 本轮结论对在案条目的影响

- F0065：机制由「未定」升级为「阻塞路径定案（§1.1 五环证据链），
  永不唤醒的原因待判别实验（§1.2）」；建议主条目按此更新，并把
  armcpu-idle-latency-us 实验并入下一次真机轮次的判别项。
- F0064：STATUS=0x1ff2000 的「干净完成」解读由主线单来源升级为
  厂商头文件 + 主线双来源定案（§2.3/2.4）；bit24 cmd_i、bit25 ds
  两位为厂商独有命名，一并入档。
- notes/55 的「继承相位不动」判断再获厂商结构解码一证（§2.5）。
