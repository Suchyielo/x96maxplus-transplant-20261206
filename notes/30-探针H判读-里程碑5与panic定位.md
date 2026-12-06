# notes/30 — 探针 H 判读：里程碑 5 达成与第二启 panic 定位

日期：2026-11-30。日志：logs/serial-20261130-probeh1.log（20,012 B，
md5 2f33f043…）、logs/serial-20261130-probeh2.log（23,860 B，
md5 e1a6c934…），Muse 已取回并逐行核对，md5 与 agent 报告一致。
用途：登记两启判读、panic 的源码级定位与下一工作包 WP13 的入口检查。

## 1. 第一启（基线预链接内核）——判据全中
六里程碑行复现；汇总行 va=0xFFFFFFF00427C000（与主机预测逐字相同），
entry 关系 ELR−pa = 0xA814488−0x767C000 = 0x3198488（精确相符）；
DBE2 前异常/ASSERT 均为 0；DBE2 后静默（预期）。
**结论：DarwinBoot 接受预链接内核并完成 EL1 交接——里程碑 5 的
交接半边真机验证完成。**

## 2. 第二启（GICv2 + 控制台内核）——内核真实执行
DarwinBoot 判据与第一启逐字相同。DBE2 之后 XNU panic 经串口打出
（全文在日志 503 行起）：
- `panic(cpu 0 caller 0xfffffff0079de4fc): Kernel data abort.
  pc 0xfffffff0078e5a34, lr 0xfffffff0078e3d18, esr 0x96000005,
  far 0x0, x0 = 0`
- 内核版本串为第六轮构建（DEVELOPMENT_ARM64_BCM2837，2026-11-30
  18:57 CST）；Zone map 已建、mach_absolute_time 在走、panic 机
  制完整工作——内核已跑过 VM/PE 初始化、进入 IOKit 平台初始化。
- **WP11 真机验证成立**：panic 输出走的正是注册的串口函数表，
  Meson 后端在真机上把字打出来了。boot-progress 字样未出现，
  是检查点次序问题（panic 在其之前），非控制台故障。

## 3. panic 符号化（对 kernel2 自带 50,761 符号表就近解析）
回溯链：kernel_bootstrap_thread → PE_init_iokit → InitIOKit →
IOPlatformExpertDevice::init → IODeviceTreeAlloc (+0x828) →
IODTMapInterruptsSharing (+0x290) → **IODTGetICellCounts (+0x2c)**
数据中止，x0=0。

## 4. 机制定位（xnu 钉版源 iokit/Kernel/IODeviceTreeSupport.cpp 逐行）
- IODTMapOneInterrupt：`parent = IODTFindInterruptParent(entry, i)` 后
  无判空直接 `IODTGetICellCounts(parent, …)`，其首步 GetUInt32 解引用
  入参——parent 为 NULL 即 FAR=0 中止，与寄存器现场（x0=0）吻合。
- FindInterruptParent 对带 interrupt-parent 的节点走 FindPHandle，
  查 gIODTPHandles 注册表；注册由 AddPHandle 在建树时对每个子节点
  调用（210 行），门槛是同时具有 `#interrupt-cells`（179–180 行，
  字面量无误）与 **`AAPL,phandle`**（159–160 行 gIODTPHandleKey）。
- **我方 ADT 的 intc 只有 Linux 式 `phandle`，没有 `AAPL,phandle`**
  → intc 从未注册 → timer 的中断映射 FindPHandle(1)=NULL → 中止。
  intc 其余要素齐全（#interrupt-cells=3、interrupt-controller、
  子节点 interrupt-parent=1），已逐项实测。

## 5. 未决子问题（WP13 入口，不猜）
上游 devicetree.py 经 grep 确认也不产出 AAPL,phandle——sheng 类设备
如何过此点尚未解释（候选：真实 generate() 的完整产出与我方重实现
make_adt.py 存在未 diff 的属性处理差异；ArmDTPlatform 运行时行为；
中断属性形态不同）。WP13 第一步是机械对照：用上游真实 generate()
分别跑 sm8550 与我方 DTB，diff intc/timer 属性，再决定我方生成器
的修法（大概率是给 intc 补 AAPL,phandle，但先解释上游再动手）。

## 6. 里程碑与状态
- **里程碑 5 达成**：预链接内核真机交接（第一启）+ 真机执行并
  输出（第二启），构建半边（F0041）与运行半边至此闭合。
- WP10：编译级通过且内核已在 cpu 0 上跑到 IOKit 平台初始化；
  GICv2 中断投递的端到端验证待 WP13 修复后的下一启。
- WP11：真机验证完成（串口 XNU 输出）。
- WP13（新开）：ADT 中断父级契约（AAPL,phandle）调查与修复。
