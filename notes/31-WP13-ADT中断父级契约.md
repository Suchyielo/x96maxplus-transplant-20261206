# notes/31 — WP13：ADT 中断父级契约（AAPL,phandle）

日期：2026-11-30。承 notes/30 §5 的未决子问题。用途：解释上游为何
不产出 AAPL,phandle 却能过点、定我方修法、登记探针 I 套件。

## 1. 机械对照（防自证清单第 2 条：对照物由参考物机械生成）
用上游真实 devicetree.py generate() 跑我方 hardware.dtb（合并 board
配置、unique-chip-id e9ed3cca5bea1ce8），产出 12,868 B ADT，与
make_adt.py 的产出逐节点逐属性 diff：**仅一处差异**——我方 BOARD
覆盖的 /defaults sleep-disabled（上游配置未设）。intc/timer/uart0
属性逐字相同，**上游 intc 同样只有 phandle、没有 AAPL,phandle**。
结论一：make_adt.py 是忠实重实现（WP8 结论再获独立验证）；
生成器不是差异来源。

## 2. 上游为何不过点：输入差异（源码+数据实证）
- xnu 侧无任何 AAPL,phandle 的写入/转译（iokit/pexpert 全域 grep
  仅三处读取）；上游 generate() 的 hardware_properties 无 else
  分支——未知属性**静默丢弃**，故 DTS 里写 AAPL,phandle 也到不了
  ADT，修法不能放 DTS。
- sm8550.dtsi 中带 interrupts 的节点（ufs 一系、GPU kgsl、gmu）
  **全部 status = "disabled"**；generate() 只导出 enabled 节点，
  故 sheng 的 ADT 里没有启用的中断消费节点，IODeviceTreeAlloc 的
  中断映射查父级这条路从未被走过——缺口是潜伏的，不是被满足的。
- 我方 timer 是启用的中断消费节点（4 PPI + interrupt-parent），
  第一个踩中：FindPHandle(1)=NULL → IODTGetICellCounts(NULL)。

## 3. 修法（生成器层，值派生不硬编码）
make_adt.py 的 hardware_properties 末尾：节点同时带 #interrupt-cells
与 phandle 时，追加同值 AAPL,phandle（intc 命中，+40 B）。已登记为
生成器头注的第三条刻意偏差。DTS 路线排除（理由见 §2 第一条）。
新 ADT：12,948 B，sha256 **6d6455a3aa1d5a009b5e3b2f99fff0b7eb944999bd0ddd4fa5956d57e95fc4cb**；
verify_adt 新增第 25 项检查（AAPL,phandle == phandle），25/25 通过。
顺带确认：IOMapper/IODMAController 也读 AAPL,phandle，但我方 ADT 无
IOMMU/DMA 控制器节点，不在当前路径上。

## 4. 探针 I 套件（单启）
与探针 H 第二启同内核（kernel2 a17f9976…）、同 DarwinBoot
（d8475353…）、同 toml，仅换新 ADT。work/probeI/ 组装：
payload md5 cfb5b85e…，uxboot.img md5 **656b98e6d4a17ff28b1f4cefc8ff0523**，
verify_package_f **56/56**。zip sha256 7e6a3349…（9,945,141 B）。
任务书：work/任务书-探针I-ADT中断父级修复-20261130.md——关键判据
是旧 panic 签名（IODTGetICellCounts/IODeviceTreeAlloc）不得复现，
DBE2 后原文抄录；兼验 WP10 的 GICv2 中断投递（走过该点后看后续
初始化/panic 位置）。

## 5. 交付（2026-11-30 21:44，含传输事故记录）
Tailscale SCP 今晚吞吐塌方（实测约 4 KB/s、两三分钟即断管）：整包
直推与 2 MiB 分片推共三次全败（0 字节/半截文件 + 孤儿 scp 锁，
均按 TOOLS.md 既定法清理）。改走 Muse 内置存储：zip 上传得公开
链接（2026-12-02 到期），由 agent 在 lingling 侧下载并以 sha256
7e6a3349… 验后使用；任务书本体（2 KB）仍经 SCP 送达且远端验哈希
（0300db82…）。教训：大文件交付在链路健康时优先 SCP，塌方时不要
硬磨——换通道并在任务书里留哈希门。
