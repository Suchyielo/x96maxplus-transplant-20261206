# notes/81 — 给接手 agent 的信息包：定时器中断问题（全部挂证据）

日期：2026-12-04。应老板要求整理。每条标来源；
推论与实测分开写，冲突时以直读证据为准。

## 1. b24 结果（agent 报告，E0126）

- 21 个汇总采样点上 `tmr`（armcpu_timer_interrupts）
  恒 0，`tl=1`（弱引用已解析）；同期 abs/cntv 推进
  约 5.05×10⁹ tick（24 MHz 折合约 210 秒）。
- 结论：XNU 阶段 PPI 27（CNTV 虚拟定时器中断）
  **从未投递**。notes/80 §2 补充 (a) 的前提
  （"PPI 27 在投递"）被此直读推翻，已在 notes/80
  就地更正。

## 2. 历史证据：探针 J 时代的"时钟中断在工作"只是推论

- notes/34（2026-11-30，探针 J 判读）原文：里程碑序中
  "dlil/ifnet 内核线程被调度并完成等待（**调度器与
  时钟中断在工作**——WP10 中断投递获日志级证据）"。
- 其实质：由线程被调度/等待完成**推论**时钟中断在
  工作，从未经计数器直读验证。b24 的计数器直读
  证据等级更高；两者冲突以 b24 为准。该推论即便
  当年成立，也只对应当时那版内核+ADT 组合。
- 原始日志在：`logs/serial-20261130-probej.log`
  （27,590 B，md5 `5bc20b6d…`，随本包附上）。
- 相关脆弱史（实测）：探针 H 时代曾因 intc 未注册
  导致 timer 中断映射 FindPHandle(1)=NULL 而中止
  （notes/30:43），经 WP13 修 ADT 中断父级契约后
  通过（notes/31：我方 timer 节点为启用的中断消费
  节点，4 PPI + interrupt-parent）。即：本项目的
  定时器问题在**注册/映射层**出过一次真故障。
- WP10 之后，据 PORTING-RECORD 与 notes 索引，
  无 ArmCpu.cpp 改动记录（未核：未做全文 grep
  复核，仅索引级）。

## 3. v1.11.4 拟读全局的精确语义（源码 ArmCpu.cpp 逐行核）

- `armcpu_irq_id` 初值 **1023**（伪中断号），
  `armcpu_irq_phase` 初值 **0**（文件第 38 行）。
  IRQ 处理函数进入即置 phase=1（941 行），
  irq_id=IAR 读数（952 行）；定时器支路置
  phase=2（967）、rtclock_intr 后置 3（969）；
  排空结束置 0（954）。
  → **判读**：若整轮 irq_id 恒 1023 且 phase 恒 0，
  是 IRQ 处理函数**从未被进入**（不止定时器，
  是一切中断都没进处理函数），故障层在
  向量/CPU 接口/DAIF；若 irq_id 出现过其它值
  （如 IPI 的 0）而独缺 27，则全局投递通、
  问题收窄到 PPI 27 本身。
- `armcpu_ipi_interrupts`：IRQ 0（SGI/IPI）计数，
  同一处理函数内自增——即上述判读的第二证据。
- `armcpu_gic_boot[8]`（560-566 行，GIC 初始化时
  快照）：[0]=GICD+0x80、[1]=GICD+0x100、[2]=GICD+0
  （CTLR）、[3]=GICD+4（TYPER）、[4]=0（v2 无
  IGRPMODR）、[5]=GICC+0x04（PMR）、[6]=GICC+0
  （CTLR，agent 称初始化序列写入 2）。
  【2026-12-04 更正（agent 指出，源码复核证实）：
  原稿把 [0]/[1] 的寄存器名标反了。GICv2 中
  0x80=IGROUPR0（组别）、0x100=ISENABLER0（使能），
  文件第 32 行声明注释与 546/552 行写点注释均明示
  此序。故 **PPI 27 使能位在 [1] 的 bit27**；
  [0]=IGROUPR0 读 0xffffffff 对应 SGI/PPI 全
  Group 1。原稿错误仅此一处解码，已改。】
  注意这是**开机快照**：与"后来被覆盖"候选之间
  还差一次活读，快照正常不能排除覆盖。
- `armcpu_timer_interrupts`：PPI 27 支路无条件
  自增（962-963 行），`diagnosePower` 只门控
  其上方 panic，不门控计数（已核）。

## 4. CNTV_CTL_EL0 判读表（v1.11.4 拟读字段）

位义：bit0 ENABLE、bit1 IMASK、bit2 ISTATUS。

| 读数 | 含义 | 指向 |
| --- | --- | --- |
| ENABLE=0 | 定时器从未被武装 | rtclock/定时器注册初始化路径（参见 §2 注册脆弱史） |
| ENABLE=1, IMASK=1 | 源头被掩 | 谁置的 IMASK（UEFI 残留？初始化序？） |
| ENABLE=1, IMASK=0, ISTATUS=1 | 条件已满足、信号未达 | PPI 通路：GICD 中 PPI27 使能/优先级/配置，或 GICC |
| ENABLE=1, IMASK=0, ISTATUS=0 | 尚未到期 | 与 tmr=0 矛盾，可排除 |

## 5. 其它已证事实（与本问题相关）

- GIC 地址（实测）：GICD 0xffc01000、GICC
  0xffc02000；定时器频率 24 MHz；PPI 27 = CNTV。
- UEFI 阶段定时器/GIC 通路工作：各轮日志可见
  ArmTimerDxe.efi 加载（如 probeL1b17.log），
  UEFI/DarwinBoot 全程正常——硬件通路无恙，
  故障在 XNU 阶段的配置/接管。UEFI 退出时留给
  内核的 GIC/定时器状态未经我方核查（未核）。
- EL 链（已证）：DarwinBoot 分叉 EL 门接受 EL2，
  DarwinEnter 以 eret 降 EL2→EL1 入 XNU；
  CNTV 是 EL1 虚拟定时器。
- 无定时器中断下已观测行为自洽：MMC 全轮询
  （IODelay 是 CNTVCT 自旋，已证工作）；launchd
  推进靠 I/O 与 IPC 事件；一切 deadline 等待
  （IOSleep 等）永久阻塞——与 b17/b19/b21 迁移
  停顿、b20/b22/b23 终末静默同形（E0125 假设）。
- 本板 DTB 只有 arm,cortex-a15-gic（agent 核，
  b24 报告）；WP10 的 GICv2 后端为我方分叉新增
  （notes/27），v3 路径未动。

## 6. 参考资料

- notes/30、31、34（探针 H/I/J 与 WP13）；
  logs/serial-20261130-probej.log；
  src/ArmCpu-x96maxplus/ArmCpu.cpp:34-43、560-566、
  941-975、962-963；probeL1b17.log（ArmTimerDxe 行）；
  agent b24 报告（E0126）。

## 7. 追加（2026-12-04，agent 静态核查回执，E0127）

- UEFI 退场定数：ArmGicV2Dxe 的 ExitBootServices 处理
  （ArmGicV2Dxe.c:512，:652 注册）禁用全部中断源并关
  CPU 接口——XNU 入口 GIC 为全关态；§5 原"UEFI 退场
  残留未核"关闭。推论：ArmCpu v2 初始化任一步未落地
  即残留全关，与 boot[1] bit27=0 支对应。
- fiq_context_init(TRUE)（arm_init.c:614/:750）仅做
  _enable_virtual_timer()：CNTV_CTL=ENABLE + 物理
  定时器 IMASK。故 ENABLE=0 支可能性下降，仍实测。
- v1.11.4 活读实现契约（agent 定，记录备查）：活读
  三项无法在 MesonMmc 内做（dist/gCpuIf 为
  ArmCpu.cpp 的 static）；ArmCpu 新增
  `extern "C" void armcpu_gic_sample(uint32_t out[3])`，
  顺序 out[0]=ISENABLER0、out[1]=GICC_PMR、
  out[2]=GICC_CTLR，MesonMmc 弱引用调用，不动既有逻辑。
- 本机未开 SMP、单核运行（agent 告）：DAIF/PPI 的
  每 CPU 注意项本轮不构成干扰。

## 8. 追加（2026-12-04，b25/b26 数据与机制评估，E0129）

- 数据集（9 采样点恒定）：g2=1；CNTV_CTL=5；
  DAIF=0x200；live ISENABLER0=0x080000ff、PMR=0xf0；
  live GICC_CTLR=0、boot[6]=0、boot[2]=0、boot[0]=0；
  irq_id=1023、phase=0、ipi=0、spiu=0、tmr=0。
  quiesce 假设由 agent 自行证伪（q=h=0）。
- 写/读不对称（agent 表，Muse 源码逐行核一致）：
  落地 = ISENABLER0 置位、GICC_PMR；被弃 =
  IGROUPR0、GICD_CTLR、GICC_CTLR。GICD_TYPER
  =0x0000fc67 可读（256 中断/4 CPU/安全扩展位=1）。
- 写点归属更正（不改变结论）：GICD_CTLR 的写在
  initDistributorV2:525（&~3）与 :534（|2），不在
  initCpuInterface 内；快照在 initCpuInterface
  使能后捕获（543-566），时序上在其后。
  initCpuInterface 写序：IGROUPR0=~0（546）、
  ICPENDR0、ICENABLER0=~0（548）、IPRIORITYR=
  0x80808080、ISENABLER0=kSgiPpiEnable=
  0x08000001（162 行定义，552 写）、PMR=0xff
  （554）、BPR=0、GICC_CTLR=2（557，注释
  "EnableGrp1 only"）。
- ISENABLER0 低位 0xff 残留：写值仅 bit0+bit27，
  UEFI 退场又逐源禁过——残留与"UEFI 阶段的清除
  写同样未落地"自洽，提示过滤不分 EL1/EL2、
  按安全态（NS）生效（推论，待 b27 证）。
- 机制评估：落地/被弃与寄存器的安全敏感度精确
  相关（组别分配与两级 CTLR 被保护；置位使能与
  PMR 放行），叠加 TYPER 安全扩展位，(a) 安全态
  过滤为当前最合机制。(b) 仿真说的文本依据
  （ArmCpu.cpp:176 注释的 hypervisor 逐寄存器
  仿真）是上游 UniXNU 的设计语境（其虚拟化目标），
  非本板链路事实——本板链上无 GIC 仿真 hypervisor
  的记录，此据偏弱（Muse 注）。
- EL 定数（答 Q2）：XNU 跑 NS EL1。链：BL31
  （EL3，厂商 ATF）→ BL33=U-Boot（NS）→ 我方
  UEFI（NS EL2，分叉 EL 门接受 EL2，notes/16）
  → DarwinEnter eret 降 EL1。EL1 的安全态随链
  为 NS。(a) 的前提（NS EL1 + 安全扩展 GIC）成立。
- b27 探针审改（Muse 建议，agent 已采大半）：
  ① ISPENDR0 bit27 二分成立（PPI 银行化，单核
  无碍；电平型 PPI 的 ISPENDR 反映实时线状态，
  与 ISTATUS=1 对照）；② HPPIR 在 CTLR=0 时
  预期 1023、不可作写前判据，须在每个 CTLR 探针
  值后复读；③ GICC_CTLR 探针值补 1（0/1/2/3），
  每值写后即回读 + 短暂观察 tmr 再写下一值，
  重点看"写 3 回 1"类 NS 视图签名；GICD_CTLR
  同样做 0/1/2/3；④ GICC_IIDR 基线：真 ARM
  GIC-400 应为 implementer 0x43B、架构版本 2，
  非 ARM 值将复活 (b)。
- Q4 预判：改 UEFI 退场不关接口大概率无效（UEFI
  同为 NS，其清除写疑似已未落地）；idle-latency
  自旋只救短睡眠、不造 tick，非系统解；若 (a)
  硬成立且 NS 视图修正无效，余路为 EL3 厂商
  SIP（未核）或 rtclock 轮询化改造（末选）。
