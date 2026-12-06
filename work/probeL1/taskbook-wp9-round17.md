# WP9 第十七轮任务书：MesonMmc v1.5（取证版）+ kernel12

背景：L1b-k11（E0078/F0062）——热路径 CMD17 轮询 spin=0
即报完成、数据却无 GPT 签名（疑完成信号不可靠、memcpy
与 DMA 赛跑，未证）；冷初始化停在 init: begin 之后（疑
CLOCK 写，未证）。v1.5 为取证版：sendCommand 加 pre/settled
状态打印（settled 带 5 ms 沉降窗）、GPT 签名失败转储
scratch 头字节、initCard 逐步打印且冷路全程不写 CLOCK；
MMC-DIAG 串 58→65。v1.5 全文已由 Muse 送达
`D:\caogao\wp9\MesonMmc-v1.5.cpp`（远端哈希已验，见下）。
本轮：同步源码 → 构建 kernel12。无脚本改动、无设备工作。

## 源码同步（组件源 MesonMmc.cpp）

- 目标：WSL `~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`
  （树内 drivers/MesonMmc 是其符号链接，不另改）。
- 改前 sha256 必须 =
  `e9ea184b80182cf940e1a7e8c3e798868db50873c4b79954fbf35b3cfc8a5eae`
  （v1.4），不符停手报告。原件备份为 `MesonMmc.cpp.r17`。
- 源文件（WSL 内路径）：`/mnt/d/caogao/wp9/MesonMmc-v1.5.cpp`，
  sha256 必须 =
  `809af7497ebeecd53b63a57e1a928f8121cf282c435e1fadf952d4b1f883f346`
  （v1.5），不符停手报告。
- 覆盖后目标 sha256 必须 = 同上 v1.5 值，不符停手报告。

## 构建

照常四步（defconfig / tree / status / build kernel）。tree 后
复核：树内 MesonMmc.cpp 哈希 = v1.5；基线脚本保持第十三轮
状态（sha256 `df0a4ee5183e35473256ded8ee842e657766b18817a20d7e95953ba4ffeb0e7b`），
本轮不改脚本。

## 验收门（全过才可改名 kernel12）

1. 四步 rc 全 0；补丁总数 64；status 行 12 / 行 83 同前。
2. 组件步证据：build 日志含 `== kernel: component-MesonMmc`
   且该步无 error；新 `libMesonMmc.a` strings：MMC-DIAG = **65**。
3. kernel.macho：sha256 **≠** `748c2d33dd71f8889c4efa395a3bc3c7a3aa9be102a4c3a803c10bc156f1bdae`（kernel11），
   报告实际大小 + sha256；strings：`= MesonMmc` = 1、
   `= NativeRamBlock` = 1、MMC-DIAG = **65**、MesonMmc ≥ 142。
4. prelink 无 Missing；kernel json 报告大小 + sha256。

全过 → 改名 `kernel12-prelinked.macho` / `kernel12-prelinked.json`
归档 `D:\caogao\wp9\`。任一门不过 → 停手报告，不重试、不改
其他代码；按日志保全条款：失败步完整日志先拷 `D:\caogao\wp9\`，
kernel 步失败另拷 compile.log 为 `component-MesonMmc-r17-full.log`。

本轮不做设备工作：盒子不上电，串口/SD 不动。
报告追加 `wp9-说明.txt`（保持前段逐字节不变）。
