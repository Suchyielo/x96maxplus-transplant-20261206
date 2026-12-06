# lingling-current — 执行机驱动源码快照（2026-12-04）

本目录是 2026-12-04 从执行机 lingling 的 WSL 构建树
（~/unixnu-build/）只读回拉的四个目录当前状态，
经哈希核对后入档：

- `MesonMmc-x96maxplus/` — MesonMmc 驱动真实源码目录
  （构建输入正本；MesonMmc.cpp 为当前版，另含 .r14 起
  的历史版本文件）。注意：`src/MesonMmc-x96maxplus/`
  里是较早的正本存档（至 v1.11.2），本目录更新。
- `ArmCpu-x96maxplus/` — ArmCpu 分叉当前状态（含
  armcpu_gic_sample 等 b25/b26 诊断字段的实现）。
- `RamBlock-x96maxplus/` — RamBlock 分叉当前状态。
- `UniXNU-x96maxplus/` — 设备仓库当前状态（board.toml、
  defconfig、patches、unixnu.lock）。

这是单点快照，不自动同步；后续状态以执行机为准，
回拉时替换本目录并更新本页日期。
