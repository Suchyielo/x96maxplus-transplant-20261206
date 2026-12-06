# WP9 第十五轮任务书：MesonMmc v1.3（START 对齐 + 分段诊断）+ kernel10

背景：L1a-k9（E0073）——write32 修复有效（data abort 消失），
但 CMD17 不返回、内核静默停住。Muse 全面分析（notes/51 /
F0060）后出 v1.3：snapshot 增 START(0x40) 原值；sendCommand
开头写 START=0 并补 CMD_RSP=0（对齐 Linux request/start_cmd
写序）；mode-1 分段打印与轮询进度打印；MMC-DIAG 串 45→51。
v1.3 全文已由 Muse 送达 `D:\caogao\wp9\MesonMmc-v1.3.cpp`
（远端哈希已验，见下）。本轮：同步源码 → 构建 kernel10。
无脚本改动、无设备工作。

## 源码同步（组件源 MesonMmc.cpp）

- 目标：WSL `~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`
  （树内 drivers/MesonMmc 是其符号链接，不另改）。
- 改前 sha256 必须 =
  `a83d72fb6bf9013f7a20848ea17cd74bce08689f0b926ea0b7f7697a365c00ad`
  （v1.2），不符停手报告。原件备份为 `MesonMmc.cpp.r15`。
- 源文件（WSL 内路径）：`/mnt/d/caogao/wp9/MesonMmc-v1.3.cpp`，
  sha256 必须 =
  `2eef85276960a072690f0970b65daa2801309bbb8bb117ee9eaa876aaab0a2c3`
  （v1.3），不符停手报告。
- 覆盖后目标 sha256 必须 = 同上 v1.3 值，不符停手报告。

## 构建

照常四步（defconfig / tree / status / build kernel）。tree 后
复核：树内 MesonMmc.cpp 哈希 = v1.3；基线脚本保持第十三轮
状态（sha256 `df0a4ee5183e35473256ded8ee842e657766b18817a20d7e95953ba4ffeb0e7b`），
本轮不改脚本。

## 验收门（全过才可改名 kernel10）

1. 四步 rc 全 0；补丁总数 64；status 行 12 / 行 83 同前。
2. 组件步证据：build 日志含 `== kernel: component-MesonMmc`
   且该步无 error；新 `libMesonMmc.a` strings：MMC-DIAG = **51**。
3. kernel.macho：sha256 **≠** `f78e27626407a858e31203427acef1e601abf8d27f1785c783032f878dc1e94f`（kernel9），
   报告实际大小 + sha256；strings：`= MesonMmc` = 1、
   `= NativeRamBlock` = 1、MMC-DIAG = **51**、MesonMmc ≥ 142。
4. prelink 无 Missing；kernel json 报告大小 + sha256。

全过 → 改名 `kernel10-prelinked.macho` / `kernel10-prelinked.json`
归档 `D:\caogao\wp9\`。任一门不过 → 停手报告，不重试、不改
其他代码；按日志保全条款：失败步完整日志先拷 `D:\caogao\wp9\`，
kernel 步失败另拷 compile.log 为 `component-MesonMmc-r15-full.log`。

本轮不做设备工作：盒子不上电，串口/SD 不动。
报告追加 `wp9-说明.txt`（保持前段逐字节不变）。
