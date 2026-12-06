# WP9 第十四轮任务书：MesonMmc v1.2（write32 实参修复）+ kernel9

背景：L1a-k8 真机首跑（E0071）——驱动启动成立，但首条 CMD17
在 sendCommand 内 data abort：177–179 行三处 write32 实参顺序
反（签名 (base, offset, value)，却传了 (base, 值, 偏移宏)）。
Muse 已在 canonical 源码修复并全量审计（全文 13 处 write32
仅此 3 处反，其余与全部 read32 皆正确）。本轮把同一修复落到
lingling 的组件源并重编内核。无脚本改动、无设备工作。

## 源码改动（组件源 MesonMmc.cpp，一处）

- 文件：`~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`
  （WSL 侧组件源；树内 drivers/MesonMmc 是其符号链接，不另改）。
- 改前 sha256 必须 =
  `632ab87ab1e932fd6dd5d621d2cc759602818db27bcf927cd951e7eef00d3ac3`
  （v1.1），不符停手报告。备份后缀 `.r14`（保留原件）。
- 改动（sendCommand 内，连续 3 行）：

改前：
```
  write32(base, cmd, SD_EMMC_CMD_CFG);
  write32(base, dataPhys, SD_EMMC_CMD_DAT);
  write32(base, arg, SD_EMMC_CMD_ARG);
```
改后：
```
  write32(base, SD_EMMC_CMD_CFG, cmd);
  write32(base, SD_EMMC_CMD_DAT, dataPhys);
  write32(base, SD_EMMC_CMD_ARG, arg);
```

- diff 必须仅此 3 行（+3/-3，同一 hunk）；改后 sha256 必须 =
  `a83d72fb6bf9013f7a20848ea17cd74bce08689f0b926ea0b7f7697a365c00ad`
  （v1.2，Muse 预算），不符停手报告。

## 构建

照常四步（defconfig / tree / status / build kernel）。tree 后
复核：树内 MesonMmc.cpp 哈希 = v1.2；基线脚本仍为第十三轮
状态（sha256 `df0a4ee5183e35473256ded8ee842e657766b18817a20d7e95953ba4ffeb0e7b`，
含 .personality-mode 戳块），本轮不改脚本。

## 验收门（全过才可改名 kernel9）

1. 四步 rc 全 0；补丁总数 64；status 行 12 / 行 83 同前。
2. 组件步证据：build 日志含 `== kernel: component-MesonMmc`
   且该步无 error；新 `libMesonMmc.a` strings：MMC-DIAG = 45。
3. kernel.macho：sha256 **≠** `94b0800261de922c9350fb24652022992432349807ae4471fca11dc87288aa7b`（kernel8），
   报告实际大小 + sha256；strings：`= MesonMmc` = 1、
   `= NativeRamBlock` = 1、MMC-DIAG = 45、MesonMmc ≥ 142。
4. prelink 无 Missing；kernel json 报告大小 + sha256。

全过 → 改名 `kernel9-prelinked.macho` / `kernel9-prelinked.json`
归档 `D:\caogao\wp9\`。任一门不过 → 停手报告，不重试、不改
其他代码；按日志保全条款：失败步完整日志先拷 `D:\caogao\wp9\`，
kernel 步失败另拷 compile.log 为 `component-MesonMmc-r14-full.log`。

本轮不做设备工作：盒子不上电，串口/SD 不动。
报告追加 `wp9-说明.txt`（保持前段逐字节不变）。
