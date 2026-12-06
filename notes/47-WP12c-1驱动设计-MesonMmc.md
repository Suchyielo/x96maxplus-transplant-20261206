# 47 WP12c-1 驱动设计：MesonMmc（2026-12-01）

> 用途：Meson SD_EMMC 的 XNU 块驱动实现蓝图，喂组件骨架与
> 分轮探针。输入逐字读：U-Boot meson_gx_mmc.c（415 行）+
> meson_gx_mmc.h（94 行）、NativeEmmc.cpp 结构与 README、
> ShengUfs RootLayout.h/RootPublication.h（notes/46 §7）、
> 本机 DTB 的 sd 节点（notes/46 §3）。完成度：设计级，
> 寄存器数值均引自上述原文，未上机验证。

## 1. 组件形状（照 NativeEmmc 的成例）

新组件 `src/MesonMmc-x96maxplus/`（device 仓 local.toml
[[source]] 接入，components 与预链接根照 RamBlock 的接法）：

- **主机层**（自由函数，映射寄存器基址后轮询操作）：
  reset/status 清理、setClock、sendCommand、readBlocks。
- **布局层**：GPT 找 `userdata` 分区 + SHNGROOT 校验
  （RootLayout 逻辑移植，几何改 512 B LBA，见 §4）。
- **发布层**：根服务 `MesonMmc`（IOService，IOResources
  个性挂载——与 RamBlock 同路，寄存器基址走配置常数；
  DT 挂载后置）探卡→建发布计划→发布线程；每窗口一个
  `MesonMmcBlock`（IOBlockStorageDevice，configure(name,
  lba, size)，doAsyncReadWrite 做窗口相对→整盘绝对换算）。
  发布顺序 SystemOS 先、OS 后（RootPublication 纪律）。
- **诊断**：MMC-DIAG 串口行（照 NRB-DIAG 先例）：控制器
  寄存器快照、每条命令的索引/响应/状态、布局解析结果、
  窗口发布结果。探针轮次靠它判读。

## 2. 主机层规格（SD_EMMC_B，TF 槽）

- 基址 **0xFFE05000**，寄存器窗 0x800；IRQ SPI 190（v1
  全轮询，不用中断）。关键寄存器（偏移引 meson_gx_mmc.h）：
  CLOCK 0x00、CFG 0x44、CMD_ARG、CMD_DAT、CMD_CFG、
  CMD_RSP/RSP1..3、STATUS、IRQ_EN 0x…（以头文件为准，
  实现时逐项抄录并在代码注释标出处行）。
- **时钟**：CLOCK 源选 24 MHz（CLK_SRC_24M），分频
  DIV_ROUND_UP(src, target)；**SM1 必须 CLK_CO_PHASE_270**
  （U-Boot 原文注释：SM1 在 CO_PHASE_180 下 50 MHz 以上
  不稳；我方 v1 最高 25 MHz 仍照 270 写，免变量）；
  TX_PHASE_000。识别期 400 kHz，传输期先 25 MHz。
- **CFG**：BUS_WIDTH（1→识别，4→传输）、BL_LEN=ilog2
  （512→9）、RESP_TIMEOUT_256、RC_CC_16、AUTO_CLK 置位、
  SDCLK_ALWAYS_ON 清零（U-Boot probe 原文）。
- **命令通路**（U-Boot send_cmd 原文）：组 CMD_CFG
  （cmdidx、RESP_128/R1B/NOCRC/NO_RESP、DATA_IO|
  BLOCK_MODE|块数、DATA_WR、TIMEOUT_4S、OWNER、
  END_OF_CHAIN）→ 写 CMD_DAT=数据物理地址 → 写
  CMD_ARG → 轮询 STATUS.END_OF_CHAIN（超时 10 s 级，
  我方收紧到命令级 500 ms 并报 MMC-DIAG）→ 查
  RESP_TIMEOUT/ERR_MASK → 读 CMD_RSP(3..0) → 写
  STATUS_MASK 清状态。**单描述符 DMA 直达内存，无 FIFO
  PIO**——GX 族设计如此，主机层因此很薄。
- **DMA/缓存**：bounce 缓冲用 IOBufferMemoryDescriptor
  （连续物理内存），读前 prepare、读后 complete（XNU 的
  同步语义处理缓存），单次 ≤511 块（U-Boot DM 的 b_max；
  CMD_CFG 块数字段上限在实现时对头文件核）。
  doAsyncReadWrite 在驱动工作队列上同步执行后回调完成
  （RamBlock 同款异步外形、同步内核）。
- **卡初始化序列**（SD）：CMD0 → CMD8(0x1AA) → 循环
  ACMD41（CMD55+CMD41，HCS+3.3V 窗）至忙清 → CMD2 →
  CMD3（取 RCA）→ CMD9（CSD→容量）→ CMD7（选卡）→
  ACMD6 置 4 位 → CMD16(512)。每步响应/状态进 MMC-DIAG。
  容量 = CSD 解码（SDHC/SDXC 走 C_SIZE 22 位式）。

## 3. 假设（探针 L1 验）

- **A1 时钟/管脚持续**：盒子 U-Boot 每启都从本卡读启动
  文件（cfgload 链），sd_emmc_b 的时钟门与 pinmux 已被
  U-Boot 配好；UEFI/DarwinBoot 不动 MMC。XNU 侧无时钟/
  pinctrl 驱动，依赖此状态持续。L1 先回读 CLOCK/CFG
  寄存器快照入日志验之；若被关，备选是直写 HHI 时钟门
  寄存器（地址从 DTB 时钟控制器节点取，列为 L1 失败时
  的第一修法）。
- **A2 卡电源持续**：同 A1（U-Boot 已给卡上电）。CMD0
  有响应即证伪/证实。

## 4. 布局层适配点

- RootLayout 的 GPT 校验按 4096 B LBA 写死（UFS）；
  我方按 **512 B** 重写几何：GPT 头在 LBA1、项 128 B、
  CRC 规则同源（IEEE 反射 CRC32，逻辑可直接搬）。
- `userdata` 按 GPT 分区名（UTF-16LE）匹配——卡布局由
  我方写卡工具定：p1 FAT 名任意、p2 名 `userdata`。
- SHNGROOT 校验逻辑（SHA256 自检、窗口边界/重叠/命名、
  flags 判定）与扇区单位无关，逐字搬。
- hostRead 原语：整盘绝对 LBA 的 512 B 读（布局层内部
  以 4 KiB 块读 GPT/清单时由原语聚合）。

## 5. 配置面（照 NativeEmmc 的 CONFIG 先例）

`CONFIG_XNU_MESONMMC_*`：REG_BASE（默认 0xFFE05000）、
F_MAX（25 MHz）、TRANSFER_BLOCKS、DIAG 开关。OS/
SystemOS 的 UUID 不进驱动（根匹配走 ADT root-matching，
notes/46 §2；NativeEmmc 的 UUID 配置是其 VerifiedRoot
一体化的需要，我方认证走 kernel7 的 owner-root 线，
驱动只管发布）。

## 6. 分轮探针

- **探针 L1（驱动单独验）**：kernel = kernel6 + MesonMmc
  组件（roots 不动根匹配），卡 = 现有 FAT 分区后加一个
  小 p2 `userdata`，内装**微型 SHNGROOT 镜像**（清单 +
  两个小窗口，窗口内容为已知图案，离线可算 FNV）。
  判据：卡初始化全序 MMC-DIAG 无失败；GPT/清单解析
  ok；两窗口 media 发布；对窗口的读经 RamBlock 式校验
  和（日志打印窗口首块 FNV 与离线值对死）。根仍走旧
  RamBlock 桩（initrd 不变），系统行为不回退——L1 只
  增旁路证据，不动主线。
- **探针 L2（合流）**：即 WP12c-5：真 userdata 镜像 +
  kernel7（owner-root + root-match）+ Data 种子。

## 7. 构建与接线

- 组件仓 `src/MesonMmc-x96maxplus/`：Info.plist 个性
  （IOProviderClass=IOResources、IOResourceMatch=IOBSD
  ——与 RamBlock 的启动时机对齐，存储栈起来前就绪）、
  MesonMmc.cpp、configs（x96maxplus.config）。
- device 仓 board.toml：components 加 MesonMmc；
  [kernel.prelink] roots 视 L1 判据决定是否加（驱动要
  在根匹配前发布窗口——预链接内置最稳，照 RamBlock
  入根的先例）。
- 本地构建门：组件编译 rc=0、strings 见 MMC-DIAG、
  内核尺寸仍在已证尺寸级（驱动约数十 KB，无风险）。

## 补记（2026-12-01，L1a-k8 后）：v1.2 修复 write32 实参反序

L1a-k8 真机首跑（E0071/F0059）：驱动启动、快照可读，但第一条
CMD17 在 sendCommand 内 data abort——177–179 行三处
write32(base, 值, 偏移宏) 实参顺序反（签名是 (base, offset,
value)），命令字被当偏移。全文 13 处 write32 仅此 3 处反。
v1.2（sha256 a83d72fb6bf9013f7a20848ea17cd74bce08689f0b926ea0b7f7697a365c00ad）
仅对调该三处；交付前已按清单新条对全部 write32/read32 调用点
做角色审计（偏移位全为 SD_EMMC_* 宏，零问题）。教训入防自证
清单：实参个数/类型核对之外必须验角色/顺序。

## 补记（2026-12-01，L1a-k9 后）：v1.3 诊断与 START 对齐

L1a-k9（E0073）：write32 修复有效（abort 消失），但 CMD17
不返回、静默停住。定界分析见 notes/51（F0060）：卡点在
snapshot 与 CMD17 结果打印之间，分配段已反证完成，轮询
有界——疑点集中于 prepare#2 / 寄存器写 / 轮询 MMIO 读。
v1.3（sha256 2eef85276960a072690f0970b65daa2801309bbb8bb117ee9eaa876aaab0a2c3）：
snapshot 增 START(0x40)；sendCommand 开头写 START=0 并补
CMD_RSP=0（Linux request/start_cmd 写序）；mode-1 分段
打印与轮询进度打印（verbose 仅 mode 1）；轮询上界 2M spin。
MMC-DIAG 串 45→51。

## 补记（2026-12-01，L1a-k10/L1b 后）：v1.4 热路径优先

L1a-k10（E0076/F0061）：mode 1 全过——CMD17 ok=1、
resp=0x900、sig510=55aa，A1/A2 证实，START 继承值 0x0
（F0060 头号假设推翻）。L1b 卡在 initCard 冷初始化内
（CFG 重写/setClock/CMD0 一带，无失败打印、落点未证）。
v1.4（sha256 e9ea184b80182cf940e1a7e8c3e798868db50873c4b79954fbf35b3cfc8a5eae）：
mode 2/3 改热路径优先——继承状态直接 findLayout（布局
读取只需 CMD17/18，与 RCA 无关；卡大小由 GPT
last-usable-LBA 导出，findLayout 两处 gCardBlocks 边界
加非零守卫），成功即置 gCardReady；失败才落冷 initCard
并重读。verbose 扩到全部 mode；initCard 加阶段打印
（begin/clock 回读/cmd8/acmd41/rca+blocks）。MMC-DIAG
51→58。

## 补记（2026-12-01，L1b-k11 后）：v1.5 取证版

L1b-k11（E0078/F0062）：热路径 CMD17(arg=1) 轮询 spin=0
即报完成、数据却无 GPT 签名；其后 EOC 又自行变 0——EOC
在本板寄存器模式下不是可靠完成沿，疑轮询提前退出与
memcpy 赛跑（未证）。冷路停在 init: begin 之后、clock
打印之前：三写与 setClock 之间，CLOCK 写（src 编码与继承
值不同）为首要嫌疑（未证）。参考原文复读确认：主线
U-Boot/Linux 均为命令**后** W1C 清 STATUS + 长超时。
v1.5（sha256 809af7497ebeecd53b63a57e1a928f8121cf282c435e1fadf952d4b1f883f346）：
sendCommand 加 pre/settled 两点状态打印（settled 带 5 ms
沉降窗，若赛跑成立数据将同时转正）；GPT 签名失败转储
scratch 头 16 字节 + 510/511；initCard 每写后加打印，
且冷路全程不写 CLOCK（保留继承时钟，含尾部全速写一并
跳过）。MMC-DIAG 58→65。
