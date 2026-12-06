# 52 — 备份挖掘：MMC 挂起问题的线索（E0074）

日期：2026-12-01。老板问「你电脑上的那几个备份分析了吗」——
此前只做过首日系统识别级分析（E0007/F0005），未针对 MMC
交接状态挖过。本轮对 bf01-extract（LOS 备份解出件）定向挖掘：

## 挖到什么

1. **uxdtb.img 的出处钉死**：CE_FLASH.img 里的 losdtb.img
   与我们链上在用的 uxdtb.img **逐字节相同**（sha256
   e49d197f…49e5）。LOS boot.img 的 resource 包（AML_ 多 DTB）
   里 dtb3（94,508 B）是同一 DTB 的包内版。
2. **原厂 sd@ffe05000 节点**（LOS 包内 DTB、CE_FLASH losdtb、
   CoreELEC device_trees/sm1_s905x3_4g_1gbit.dtb 三份互证，
   内容基本一致）：compatible amlogic,meson-mmc-sm1；
   clocks = core/clkin0/clkin1/clkin2/xtal；bus-width 4；
   cap-sd/mmc-highspeed；max-frequency 100 MHz；
   **无 resets 属性、无 dram-access-quirk**——DT 层面没有
   我方漏掉的板级怪癖声明（与 F0060 的排除项互证）。
3. **本机跑得通的内核都是 mainline meson-gx-mmc 家族**
   （LOS 内核 strings 有 amlogic,meson-mmc-sm1 等 compatible
   全家；CoreELEC 同）——即我方镜像的同一驱动。差别不在
   寄存器模型，在于它们有完整 clock/pinctrl/regulator 框架、
   probe 时从零初始化控制器；我方 mode 1 刻意不初始化、
   信交接状态（A1/A2）——备份反过来强化了「未证的就是
   交接状态本身」这一定界。
4. **厂商 U-Boot 定版**：bootloader.img 内版本串
   「U-Boot 2015.01 (Aug 17 2020 - 19:26:30)」——Amlogic
   定制分支，不是 mainline；其 MMC 驱动行为不能用 mainline
   meson_gx_mmc.c 的交接预期代替。F0060 的头号假设
   （START 残留）因此保持成立且更具体：交接状态由这支
   2020 年厂商驱动产生。二进制多为压缩/碎片化字符串，
   静态反汇编成本高；v1.3 的 START 快照是更便宜的决定性
   取证，未做反汇编（明确未核项）。

## 还没挖的矿脉（留作 START 假设落空时的下一步）

- Slimbox 备份（bf-slimbox-coreelec/x96-backup-full.rar，
  未解开）：购机 Android 9 的**厂商内核**带 Amlogic 自家
  MMC 驱动——若 START 假设落空，它如何从冷/热状态初始化
  控制器就是下一份要逐字读的参考。
