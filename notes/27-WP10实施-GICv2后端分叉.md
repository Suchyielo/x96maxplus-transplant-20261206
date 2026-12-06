# notes/27 — WP10 实施：ArmCpu GICv2 后端分叉（托管定案 + 计划）

日期：2026-11-30。承 notes/23（WP10 结论：分叉 ArmCpu 加 GICv2 后端，
改动清单在 23 §4，本文不重复）。
用途：定分叉的托管/接线方式（构建时如何让 WP9 管线用上我们的 ArmCpu），
并给出实现与验证的顺序。喂：WP10 编码、WP9 第六轮（GICv2 内核）、探针 H 批次设计。

## 1. 托管定案：设备仓库 local.toml 覆盖 → 同级分叉目录

机制（UniXNU 工作副本 docs/building.md "Local modules" 节 + scripts/unixnu/feeds.py 通读）：
模块来源优先级 1–7，`--local-module` 最高，**第 4 位是设备仓库的
`local.toml`**：feeds.read_sources() 最后处理设备 local.toml，其
`[[source]]`（kind/name/local）覆盖同名目录条目；相对路径以设备仓库
目录为基。`unixnu status` 会把这类来源标为 local（不入 lock，与我方
SoC 仓库同一状态）。

生态先例：alioth 两台设备的可用镜像都用分叉 ArmCpu，但靠命令行
`--local-module driver:ArmCpu=../ArmCpu-alioth` 传入——其设备记录
（docs/devices/alioth-bangbang0822.md:65）自己把这点列为缺陷
（"overrides that no repository records"）。我方改用 local.toml 落盘，
任何按本设备仓库的构建自动用分叉，无需命令行约定。

落地（2026-11-30 已完成并验证）：
- 分叉目录 `src/ArmCpu-x96maxplus/`：UniXNU drivers/ArmCpu 的逐字副本，
  已与只读克隆 `~/workspace/tvbox/src/UniXNU/drivers/ArmCpu` 做
  `diff -r` 全等验证（分叉基线 = 钉版 5f370269 的目录形态）。
- 设备仓库新增 `local.toml`：一条 [[source]] driver/ArmCpu →
  `../ArmCpu-x96maxplus`（两地同级布局，相对路径两边一致）。
- 验证：本地 `unixnu status` 输出 `driver ArmCpu local (feeds)`，
  其余组件不变；patches.plan 仍 61 条。

## 2. 实现顺序（编码在分叉目录内进行）
1. 按 notes/23 §4 的改动清单在 mapGic 的 compatible 分发点加 v2 后端，
   v3 路径逐字不动；新增代码集中在 v2 命名函数里，便于对照审查。
2. 实现时先核一件 ADT 契约：v2 后端要从 /arm-io/intc 的 reg 读
   GICD/GICC 基址与窗口——我方 ADT 的 intc reg 来自 WP7 DTS，
   notes/23 要求 GICC 窗口导到 0x2000（覆盖 GICC_DIR +0x1000）；
   若 DTS 里 GICC 仍是库存的 0x100，按"改 DTS→重编 DTB→重生成 ADT"
   链修正，并同步 WP8 校验。
3. 主机侧验证：(a) 用树内 build-arm-driver.py 的同款编译路径单独编
   分叉（脚本参数照 components.toml 的 build 条目：build-arm-driver.py
   ArmCpu）；(b) 本地 defconfig/tree/status 复跑，确认树里链接进的是
   分叉目录；(c) 反汇编/符号检查 libArmCpu.a 里 v2 符号在、v3 符号不变。
4. lingling 第六轮：build kernel（local.toml 自动生效，无新参数）→
   新预链接内核 + kernel.json，回传哈希；本机拉回验哈希。

## 3. 探针 H 改为两启批次（按老板的攒批节奏）
- 第一启：现有预链接内核（6866163e…，库存 ArmCpu）——基线问题：
  DarwinBoot 是否接受预链接内核并完成交接（载荷打包/契约层）。
- 第二启：GICv2 内核——增量问题：ArmCpu v2 后端在真机上的行为
  （mapGic 分发、中断控制器初始化、定时器）。
两启同卡、任务书一次写全；判据在任务书里按契约先行原则分别定义
（第二启的可见性仍受 WP11 控制台牵制，不预设串口能看到 XNU 输出）。

## 实施状态（2026-11-30 晚，本节为续记）
- GICv2 后端已写入分叉（ArmCpu.cpp，相对钉版 22 个 hunk、+182 行级）：
  mapGic compatible 分发（v2 门：GICD≥0x1000、GICC≥0x2000、PIDR2@0xFE8
  架构位==2）、initDistributorV2、initCpuInterface（banked + GICC，
  EOImode 0）、interrupt 的 GICC_IAR/EOIR（EOIR 回写完整 IAR 含 SGI
  源 CPUID）、signalCPU 的 GICD_SGIR、spiAttach/spiIpi 的 ITARGETSR、
  睡眠/静默路径经 gicGroup1() 分发。v3 路径除分发点外逐字未动
  （diff hunk 清单已核）。
- 诊断入口 armcpu_gic_diag / armcpu_sgi_selfprobe / armcpu_ipi_selftest
  保持 v3 系统寄存器实现：已 grep 组装树确认无树内调用者（仅工具用），
  FORK.md 已注明本板禁用。
- 组件自带 tools/check-mmio-access.py 已过（xcrun shim + 本地 LLVM 18；
  探针只依赖未改的访问器函数）。
- `unixnu tree` 已实证 drivers/ArmCpu 符号链接指向分叉目录。
- ADT 侧前置：sm1.dtsi 的 GICC reg 已由 0x100 改 0x2000（notes/23 §4）；
  DTB/ADT 重生成待 dtc 恢复后执行（本机 dtc 被运行时部署冲掉，重装中），
  完成后更新探针 H 校验里的 ADT 钉值。
- 全量编译验证在 lingling 第六轮（build kernel，local.toml 自动生效）。
