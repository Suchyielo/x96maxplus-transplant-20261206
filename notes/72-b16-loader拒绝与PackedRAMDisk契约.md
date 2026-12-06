# notes/72 — b16 的 loader 拒绝：根因与 PackedRAMDisk 契约

日期：2026-12-03。输入：probeL1b16.log 原件（19,269 B /
866a0551…，Muse 验）；DarwinBoot 分叉源码；RamBlock
分叉源码；ADT 生成器。

## 1. 现象

b16 在内核启动前被 DarwinBoot 拒绝：

```
DARWINBOOT: used 8657436672 window 268435456 kernel 67420160 ramdisk 8589934592
DARWINBOOT: boot refused: Bad Buffer Size; firmware retained
```

ramdisk 记账 = 8,589,934,592（种子的**逻辑**大小），
window 仅 256 MiB，used 超限 → EFI_BAD_BUFFER_SIZE。

## 2. 契约链（逐环读原文）

- DarwinBoot.c（分叉）:994：`RamdiskBytes = KeepPacked ?
  Request->RamdiskSize : RamdiskExpandedSize`——不保打包
  就按展开尺寸记账，8 GiB 必然爆窗。
- KeepPacked 由 ADT 决定：AdtNode（:360-376）在
  /chosen/memory-map 里见到名为 **PackedRAMDisk** 的
  16 B 槽位即置 TRUE；RAMDisk 与 PackedRAMDisk 只能有
  一个（第二个候选直接判非法）。:931 另要求文件本体
  确为打包格式（DBRDISK1，我们的 .dbr 满足，日志中
  DarwinBoot 已按逻辑尺寸展开记账即其识别证据）。
- 内核侧：NativeRamBlock::start（分叉 :360-376）读同一
  memory-map：PackedRAMDisk 与 RAMDisk 只能居其一
  （两者并存拒绝）；packed 路径走 ramPackedLayout 解析
  DBRDISK1，逻辑 >2 GiB 走稀疏路径（只存非零页）。
  **kernel21 已含此实现，无需重构建。**
- 我方缺口：ADT 生成器（make_adt_b11.py:277）写死
  `RAMDisk` 槽名——那是 stub 时代（raw 小镜像）的正确
  形态；换成打包种子后，槽名必须随之改成 PackedRAMDisk。
  载荷校验器的 F 节断言同样编码了 stub 形态
  （「RAMDisk 在、PackedRAMDisk 不在」），b17 已翻转。

## 3. 修复（b17，纯套件轮）

- 生成器加 `packed` 参数（默认关，回归门：默认重生成
  = 235c9938… 逐字不变）；packed 变体 ADT 13,208 B /
  5a5ed590…，与 b11 ADT 解析对 diff **仅一处**：
  memory-map 的 RAMDisk → PackedRAMDisk。
- 校验器 F 节断言翻转；其余（kernel21 针、种子针、
  TOML 针回填）照常。58/58。
- 预期记账：RamdiskBytes = 1,077,376（打包本体），
  used ≈ 68.5 MB < 256 MiB 窗，loader 应放行；
  NRB-DIAG 应出现 packed=1 一组见证行。

## 4. 教训（记入防自证清单候选）

载荷换了**形态**（raw → packed）时，凡按形态分支的
消费者都要重扫：loader 的记账、ADT 槽名、校验器断言
三处都编码了旧形态。本轮预判表（notes/71 §4）全部站在
内核侧，漏了 loader 这一环——预描范围要含「固件 →
loader → 内核」的完整交付链，不只内核内的消费者。

## 5. 参考资料

- probeL1b16.log 492–497 行；DarwinBoot.c（分叉）
  :324-376、:923-994、:1014、:1037-1040；
  NativeRamBlock.cpp（分叉）:356-398 与 FORK.md；
  make_adt_b11.py:245、:277、:321；notes/62/66（种子
  与打包形态的原始设计）。
