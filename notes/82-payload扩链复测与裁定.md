# notes/82 — payload 扩链：独立复测与裁定（E0128）

日期：2026-12-04。触发：kernel25 = 51,179,520 B
（`87a66676…`，agent 报告），比 k24 大 16,384 B，
原位换核脚本因尺寸不等拒收；uxboot 已达硬顶。

## 1. Muse 独立复测（card-b21-head.img 本地解析）

- payload 54,525,952 B；FAT16：bps=512、spc=8
  （簇 4,096 B）、nfats=2、fatsz=52 扇区；
  总簇 13,294；空闲 488 簇（1,998,848 B），首批
  空闲簇 12808、12809、…表项全 0x0000。
- 两份 FAT 副本逐字节一致。
- kernel.macho：首簇 17，链长 12,491 簇 =
  51,163,136 B 恰满；**链全连续（17..12507，
  单一 run）**——agent"现有链非连续"的前提不准，
  扩链将引入该文件首个跳变（12507→12808）。
- 与 agent 测量逐项对照：除链连续性外全吻合。
- k24/k25 尺寸均为簇整数倍（12,491 / 12,495），
  扩链后文件末尾恰落簇界，无半簇残字节问题。
- verify_package_b21.py 全文 grep：无空闲簇/链
  结构断言；其 FAT 层门为 pyfatfs 逐文件提取哈希，
  另有总图上限、ramdisk_size==payload、payload
  尺寸==shim+FD 三断言，扩链均不触碰（kernel 钉值
  需换 k25 哈希）。

## 2. 裁定：扩链为正路

- 做法（agent 方案，原样批准）：追加空闲簇
  12808–12811，链 12507→12808→…→12811→EOC
  (0xFFFF)，两份 FAT 同步同写；目录项（8.3 短
  条目）size 改 51,179,520；数据照链写；重算
  boot 图 SHA-1 id。容器尺寸全不变。
- 依据：DarwinBoot 经 UEFI SimpleFileSystem
  （EDK II FatDxe）按目录 size + FAT 链读文件，
  跳变链是 FAT 常规形态；Mach-O 装载只见字节流。
- 验收门：① 生产后六件提取哈希（kernel 钉
  `87a66676…`）；② 两份 FAT 逐字一致；③ 链长
  ==12,495；④ head/uxboot/payload 尺寸不变；
  ⑤ **写卡前**：agent 经 Drive 回传 kernel25，
  Muse 在本地以自有实现独立同产，比对 head
  sha256 逐字一致才放行（独立 oracle）。
- 预算：空闲 488 簇约 1.9 MiB，约可再容 122 个
  16 KiB 台阶；耗尽前内核增长沿用扩链，耗尽再议
  （payload 总尺寸被 uxboot 硬顶锁死）。
- 备路：make_payload_b21.py 为纯 stdlib（构建不
  依赖 pyfatfs；pyfatfs 仅验证端 oracle），重建
  路径在 lingling 同样可行，作为扩链验证不过时
  的备路；两脚本随裁定一并发 agent。

## 3. 参考资料

- card-b21-head.img（Muse 本地解析， Fat 类 +
  手工 BPB 复核两路）；make_payload_b21.py /
  verify_package_b21.py（导入与断言 grep）；
  agent R30 来信（测量与方案）。
