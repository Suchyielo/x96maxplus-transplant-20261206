# WP9 第十六轮任务书：MesonMmc v1.4（热路径优先）+ kernel11

背景：L1a-k10（E0076/F0061）——mode 1 全过（CMD17 ok=1、
A1/A2 证实、START 继承值 0x0）；L1b 卡在 initCard 冷初始化。
v1.4 处置：mode 2/3 改热路径优先（继承状态直接解析布局，
失败才冷初始化）、verbose 扩到全部 mode、initCard 加阶段
打印；MMC-DIAG 串 51→58。v1.4 全文已由 Muse 送达
`D:\caogao\wp9\MesonMmc-v1.4.cpp`（远端哈希已验，见下）。
本轮：同步源码 → 构建 kernel11。无脚本改动、无设备工作。

## 源码同步（组件源 MesonMmc.cpp）

- 目标：WSL `~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`
  （树内 drivers/MesonMmc 是其符号链接，不另改）。
- 改前 sha256 必须 =
  `2eef85276960a072690f0970b65daa2801309bbb8bb117ee9eaa876aaab0a2c3`
  （v1.3），不符停手报告。原件备份为 `MesonMmc.cpp.r16`。
- 源文件（WSL 内路径）：`/mnt/d/caogao/wp9/MesonMmc-v1.4.cpp`，
  sha256 必须 =
  `e9ea184b80182cf940e1a7e8c3e798868db50873c4b79954fbf35b3cfc8a5eae`
  （v1.4），不符停手报告。
- 覆盖后目标 sha256 必须 = 同上 v1.4 值，不符停手报告。

## 构建

照常四步（defconfig / tree / status / build kernel）。tree 后
复核：树内 MesonMmc.cpp 哈希 = v1.4；基线脚本保持第十三轮
状态（sha256 `df0a4ee5183e35473256ded8ee842e657766b18817a20d7e95953ba4ffeb0e7b`），
本轮不改脚本。

## 验收门（全过才可改名 kernel11）

1. 四步 rc 全 0；补丁总数 64；status 行 12 / 行 83 同前。
2. 组件步证据：build 日志含 `== kernel: component-MesonMmc`
   且该步无 error；新 `libMesonMmc.a` strings：MMC-DIAG = **58**。
3. kernel.macho：sha256 **≠** `f120d439361aef71c5101d7dfbe415945678427a0bb706c3c4794e3bd2b64d7e`（kernel10），
   报告实际大小 + sha256；strings：`= MesonMmc` = 1、
   `= NativeRamBlock` = 1、MMC-DIAG = **58**、MesonMmc ≥ 142。
4. prelink 无 Missing；kernel json 报告大小 + sha256。

全过 → 改名 `kernel11-prelinked.macho` / `kernel11-prelinked.json`
归档 `D:\caogao\wp9\`。任一门不过 → 停手报告，不重试、不改
其他代码；按日志保全条款：失败步完整日志先拷 `D:\caogao\wp9\`，
kernel 步失败另拷 compile.log 为 `component-MesonMmc-r16-full.log`。

本轮不做设备工作：盒子不上电，串口/SD 不动。
报告追加 `wp9-说明.txt`（保持前段逐字节不变）。
