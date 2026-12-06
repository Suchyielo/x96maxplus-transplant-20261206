# notes/19 — WP7/WP8：SM1 DTS 与完整 ADT 生成（本地完成）

日期：2026-11-30。证据 E0045、结论 F0036。产物在 work/probeF/。

## WP7：DTS（数据源全实测）
- `sm1.dtsi` + `x96maxplus.dts`，dtc 1.7.0 编成 hardware.dtb（1,419 B，零警告，
  回读反编译一致——dtc 本身即独立神谕）。
- 数值来源：CPU reg 0–3、GIC 兼容串 arm,cortex-a15-gic 与 reg（notes/05 +
  本轮对 uxdtb.img 的自写 FDT 解析复核）、UART0 = aobus serial@3000 物理
  0xff803000 / SPI 193、timer PPI 13/14/11/10、psci-0.2/smc。
- **timebase-frequency = 24,000,000**：Phase A 冷启动日志里内核实测行
  `sched_clock: 56 bits at 24MHz`（E0016 日志），非手册推测。
- CPU compatible 写硅片真相 arm,cortex-a55（库存 DT 写 a53，notes/05 已纠）。
- memory 节点单段 <0, 0xF5800000>（3928 MiB，生成器硬性要求单段连续）。

## WP8：ADT 生成器（make_adt.py，按 devicetree.py 契约复刻）
- 输入 hardware.dtb + profile.toml 的 [adt]/[payload] 表 + 板级覆盖
  （defaults.sleep-disabled=1、payload.adt.chip_id=0x8011、unique-chip-id
  = e9ed3cca5bea1ce8（本机生成一次并记录）；random-seed 改确定性 sha256
  展开以便套件可复现——与上游 urandom 的有意差异，已在脚本头注明）。
- 产物 kernel.macho.adt：12,908 B，sha256 e81e94a4…。chosen 含 NVRAM proxy
  （CHRP 8192 B 银行，Adler-32 按上游算法在偏移 16）、身份、text-fixups；
  cpus×4 + psci；arm-io 导出 intc/uart0/timer。
- **arm-io 窗口 = base 0xff000000、size 0x1000000**：16 MiB 向下取整是
  0xff803000 → 0xff000000（不是我最初手算的 0xff800000，那是 8 MiB 取整）；
  生成器（按上游算法）是对的，校验器的期望值是我手算错、已机检更正——
  本轮的防自证记录：独立校验先报 FAIL，复核后确认错在校验期望而非产物。
- verify_adt.py（DarwinBoot AdtNode 转录 walker + device-tree.md 必需节点
  契约清单 + NVRAM 结构重解析）**24/24**。

## 批次套件（探针 F + eret 判别，同轮两启）
- 仪表版 DarwinBoot.efi 449e0ecd…（HCR 摘要行 + DBE2 读回打印 + VBAR_EL1 桩，
  反汇编核验：VBAR 目标 0x2000 对齐、桩在 +0x800 读 ESR/ELR_EL1）。
- uxboot1.img（最小 ADT，md5 2c1dc820…）/ uxboot2.img（完整 ADT，md5
  76f2de1f…），两变体 verify_package 各 55/55（E3 的 54 项 + VBAR 仪表项）。
