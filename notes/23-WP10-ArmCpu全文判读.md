# notes/23 — WP10：ArmCpu 全文判读（2026-11-30）

用途：里程碑 5 的 GIC 决策依据。来源：克隆 `drivers/ArmCpu/ArmCpu.cpp` 全文 1,443 行逐字读 + README + AGENTS.md；我方 ADT 实测（work/probeF/kernel.macho.adt 自写解析）。行号指克隆 fdf81eaa 的该文件。

## 1. 结论先行

**ArmCpu 没有 GICv2 路径，且 GICv3 假设深入每一层**（发现/初始化/CPU 接口/中断确认/IPI/SPI 注册全套）。`armcpu-skip-gic=1` 存在但只是 A/B 诊断（initCPU 注释原文："do not touch GIC MMIO or enable an interrupt source… the timer is left off"）——没有定时器中断就没有调度时钟，不能作为运行配置。**可行路线：分叉 ArmCpu，在 mapGic 的 compatible 分派点加 GICv2 后端**（v3 路径原样保留），改动面 = 文件中触 GIC 的约三分之一；PSCI/SMP/定时器/统计等其余部分与 SoC 无关、可直接复用。备选（自写 IOCPU 驱动）要重做 PSCI 次核启动与 ml_processor_register 契约，工作量更大且风险更高，不取。

## 2. GICv3 假设的逐点证据

| 位置 | 内容 |
|---|---|
| mapGic（~392–456） | 查 `/arm-io/intc`；compatible 长度须恰 11 且字节等于 `arm,gic-v3`；reg 须 2 区（dist ≥0x10000、redist ≥0x20000）；读 GICD_PIDR2（dist+0xFFE8）架构版本须 ==3；redistributor-stride 属性（仅接受 0x20000/0x30000/0x40000） |
| initDistributor（~458） | GICD_CTLR 的 ARE 语义（置 bit4 ARE_NS、RWP 等 bit31 清零） |
| wakeRedistributor（~476） | 按 GICR_TYPER 高 32 位 affinity 走查 redistributor 帧、VLPIS 推步长；GICR_WAKER（+0x14）睡眠位 |
| enableGic（~525） | 仅 ICC_SRE/CTLR/PMR/BPR1/IGRPEN1 系统寄存器；SRE 置不上直接 panic（"GICv3 system register interface unavailable"） |
| interrupt（~838） | ICC_IAR1_EL1 读、ICC_EOIR1_EL1 写；INTID 27（虚拟定时器）→ rtclock_intr(0)；SGI 0 → ipi_handler；其余走 SPI 注册表，未注册的 SPI 用 GICD_ICENABLER 关掉 |
| signalCPU（~895） | ICC_SGI1R_EL1；或 armcpu-spi-ipi=1 时走 GICD_IROUTER（0x6000+，v3 专有）软件 SPI |
| spiAttach（~1310） | GICD_IGROUPR/IPRIORITYR/ICFGR/IROUTER 全套 v3 偏移与 affinity 路由 |
| parkCore / sleep 段 | ICC_IGRPEN1、ICC_HPPIR1 等系统寄存器（睡眠路径，bring-up 不用） |

## 3. 与 SoC 无关、可直接复用的部分

- **PSCI**：psciConduit 从 ADT `/psci` 的 method 读 conduit（"smc"/"hvc"，4 字节含 NUL 比较）——我方 ADT 为 smc ✓。startCPU 用 PSCI 0.2 CPU_ON（SMC64 0xc4000003），entry = 内核 LowResetVectorBase 物理地址，affinity 掩码 0xff00ffffff，调前 cleanToMemory 刷 reset 区——与我方硬件（PSCI 0.2/smc、BL31）契约一致。
- **定时器**：enableCPUTimeBase 只碰 CNTV_CTL_EL0（虚拟定时器），PPI 固定 INTID 27；rtclock 由内核提供（arch timer patch 系列负责入口）。
- **CPU 注册**：ml_processor_register + IOCPUInterruptController 的既定契约；次核经 processor_start 启停、armcpu_smp_step[] 1–7 步证据计数器（上机判读时可直接用）。
- **次核 opt-in**：probe() 要求 boot-arg `smp=1` 才认次核（boot 核恒认）；clusterType 读 ml topology 的 cluster_type（'E'/'P'）。

## 4. GICv2 后端的工作面（分叉时的改动清单）

分派点：mapGic 按 compatible 分派——`arm,gic-v3` 走原路；`arm,cortex-a15-gic`（我方 ADT 现值）走 v2：
- mapGic-v2：reg 2 区 = GICD（0xffc01000）+ GICC（0xffc02000）。注意库存 DTB 的 GICC size 只有 0x100，但 GICC_DIR 在偏移 0x1000——我方 ADT 可放大导出窗口（物理译码在那儿，固件侧 WP2 只用基址）；导出 size 取 0x2000 覆盖 DIR。
- initDistributor-v2：GICD_CTLR 组使能（bit0/1）、ICENABLER/ICPENDR 清理循环（偏移与 v3 相同）。
- 无 redistributor：SGI/PPI 的配置与使能在 GICD 的 banked 区（每核一份，INTID<32）+ GICC 初始化（CTLR/PMR/BPR）。
- enableGic-v2 → GICC_CTLR 使能（EOImode=0：EOIR 同时降优先级+去活，省 DIR）、PMR=0xFF、BPR=0。
- interrupt-v2 → GICC_IAR（0x0C）/EOIR（0x10）；INTID 27 与 SGI 0 的分派逻辑不变。
- signalCPU-v2 → GICD_SGIR（0xF00）：S905X3 四核 MPIDR aff0=0..3、aff1=0，target list = 1<<aff0，简单。
- spiAttach-v2：IGROUPR/ISENABLER/ICENABLER/IPRIORITYR/ICFGR 偏移与 v3 相同；路由用 ITARGETSR（0x800，目标 CPU 位掩码）代 IROUTER。
- 次核 initCPU：v2 无 wakeRedistributor，换成每核 GICC+banked 区初始化。

## 5. ADT 侧已核对项

- `/arm-io/intc` 命名 ✓（adt-name "intc"）；`/arm-io` ranges 三元组 ✓；`/psci` method="smc" ✓。
- **/cpus/cpuN 的 reg 已被生成器压成 4 字节**（实测 00000000/01000000/02000000/03000000 = 小端 u32 0..3）——ArmCpu::probe 取 reg 首 u32 作 MPIDR affinity：A55 的 MPIDR 低字节就是 0..3 ✓ 契约成立（此点曾担心生成器写成 16 字节 <0,n> 对，实测排除；生成器对 cpu reg 有专门的转换）。
- device_type="cpu\0"（4 字节）✓ 与 probe 的 memcmp 一致。
- 待核（非阻塞）：cluster-type 属性我方 ADT 未发（DTS 无 cluster 描述），ml topology 的缺省处理未读 ArmDTPlatform 全文确认；单 cluster 四核同型（A55），缺省大概率归一簇，bring-up 阶段可接受。

## 6. 对 defconfig v2 的影响

- `CONFIG_XNU_ARMCPU=y` 保留（分叉后仍用 ArmCpu 本体）。
- 补 `CONFIG_XNU_NATIVE_RAM_BLOCK=y`（notes/22 已记）。
- 上机 boot-args 预备：`smp=1`（次核 opt-in）、`diag=1`（统计行）、`armcpu-edge=1` 待第二轮（首轮单核/多核分开验：先不加 smp 验 boot 核+定时器，再加 smp 验次核）。
