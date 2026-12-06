# notes/80 — b23 判读补记 + IOSleep 唤醒链发现（agent 源码追踪）

日期：2026-12-04。输入：probeL1b23.log 原件（Muse 验，
`7ee6fa67…`）；lingling 接手 agent 的 R29 来信（xnu 源码
逐链追踪，文件行号为其本机树内坐标）。

## 1. b23 判读（补 E0124 所缺）

- 看门狗三判：entered=1、gate closed=0、心跳=0 →
  线程进入口后第一圈 IOSleep(5000) 未返回。
- stage 捎带：51 条汇总全 `w0s=0 w1s=4`，经源码定位
  （MesonMmc.cpp 约 1330/1360 行）为采样点产物：
  汇总打印位于成功路径 CMD12 的 stageSet 之后、
  WriteBytes 之前，1024 边界几乎全由 SystemOS 多块
  读触发，故恒 Cmd12；非记录卡死。agent 的疑问关闭。
- 全序历轮最远（bulk 52224），Early boot complete 后
  静默，性质未判——§2 的假设若成立，此静默即同一根因。

## 2. IOSleep 链（agent 追踪，E0125）

- IOSleep → delay_for_interval（IOLib.cpp:1513）→
  _clock_delay_until_deadline（clock.c:1605）→
  _clock_delay_until_deadline_with_leeway（clock.c:1575）：
  `ml_delay_should_spin()` 为假且抢占层级 0、中断开时，
  走 `assert_wait_deadline + thread_block` 阻塞等唤醒。
- `ml_delay_should_spin()`（machine_routines.c:2480）在
  `cpu_idle_latency` 未设置时恒假；本构建未传
  `armcpu-idle-latency-us`。→ 看门狗线程是**阻塞等
  deadline 唤醒**，不是自旋。十余分钟不返回 = **到期
  唤醒没有发生**。b22 零心跳与此同解（同一件事）。
- 假设（agent 提出，标假设）：deadline 唤醒失效可统一
  解释三件事——看门狗哑火、b17/b19/b21 迁移停顿
  （各自第一次撞上 deadline 等待处）、Early boot
  complete 后终末静默（并非静止，是永久阻塞于某个
  超时等待）。
- Muse 侧评估：该假设简约且可证伪（agent 的
  abs/cntv/tval/tmr 判读矩阵直接判）。两点补充：
  (a)【2026-12-04 更正：本项前提被 b24 直读推翻】
  原写"PPI 27 中断本身在投递"，依据是计数代码
  无条件执行与启动全程调度在工作的印象；b24 实测
  21 个采样点 tmr 恒 0（E0126），证明 PPI 27 在
  XNU 阶段**从未投递**——调度推进靠 I/O 与 IPC
  事件即可，无需定时器中断。原判读作废；(b) thread_call 同样依赖
  deadline/callout 唤醒——Muse 原 v1.11.3 预案
  （HANDOVER §5）有此盲点，agent 改走汇总行捎带
  计时器证据（不依赖任何唤醒）更稳，采纳其设计。
- 反面检查：b17–b23 全部日志无 rtclock/timer/deadline
  异常行（Muse grep 原件）；错过唤醒本就不打印，
  与假设不矛盾。notes/77、notes/78 均未考虑此支
  （三候选全在读路径内，看门狗自身的睡眠机制被默认
  可靠——防自证清单"契约先行"应覆盖而未覆盖，记账）。

## 3. 参考资料

- probeL1b17/b19/b20/b21/b22/b23.log（异常行 grep）；
  src/ArmCpu-x96maxplus/ArmCpu.cpp:950-970（PPI 27
  计数与 rtclock_intr）、1512-1557（armcpu_stats_row
  定义与行格式）；notes/77、notes/78（deadline 支
  缺席核对）；agent R29 来信（IOSleep 链行号）。
