# WP9 第十七轮 b 任务书：MesonMmc v1.5.1（删死函数）→ kernel12

背景：第十七轮构建失败（E0079）——v1.5 删掉两处 setClock
调用后留下无调用点的定义，被 -Werror 的 unused-function
拦下；你按任务书停手正确。v1.5.1 只做一件事：整段删除
setClock 定义（其余与 v1.5 逐字相同，MMC-DIAG 仍 65）。
v1.5.1 全文已由 Muse 送达 `D:\caogao\wp9\MesonMmc-v1.5.1.cpp`
（远端哈希已验，见下）。本轮：同步 → 四步构建 kernel12。
无脚本改动、无设备工作。

## 源码同步（组件源 MesonMmc.cpp）

- 目标：WSL `~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`。
- 改前 sha256 必须 =
  `809af7497ebeecd53b63a57e1a928f8121cf282c435e1fadf952d4b1f883f346`
  （v1.5），不符停手报告。原件备份为 `MesonMmc.cpp.r17b`。
- 源文件（WSL 内路径）：`/mnt/d/caogao/wp9/MesonMmc-v1.5.1.cpp`，
  sha256 必须 =
  `ae122a1d00e876c04c622489807934ce59dc37c6ef74a4f1ccd9222a5c921348`
  （v1.5.1），不符停手报告。
- 覆盖后目标 sha256 必须 = 同上 v1.5.1 值，不符停手报告。
- 参考：v1.5 → v1.5.1 的 diff 应为**单 hunk、仅删 setClock
  定义 14 行**（含其后空行），出现其他差异停手报告。

## 构建

照常四步（defconfig / tree / status / build kernel）。tree 后
复核：树内 MesonMmc.cpp 哈希 = v1.5.1；基线脚本保持第十三轮
状态（sha256 `df0a4ee5183e35473256ded8ee842e657766b18817a20d7e95953ba4ffeb0e7b`），
本轮不改脚本。

## 验收门（与第十七轮相同，全过才可改名 kernel12）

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
kernel 步失败另拷 compile.log 为 `component-MesonMmc-r17b-full.log`。

本轮不做设备工作：盒子不上电，串口/SD 不动。
报告追加 `wp9-说明.txt`（保持前段逐字节不变）。
