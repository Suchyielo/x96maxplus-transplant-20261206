# WP9 第十九轮任务书：MesonMmc v1.7 同步 + kernel14 构建

## 同步（先验后换）
- 同步前构建树里的 MesonMmc.cpp 必须是 v1.6：sha256 `4dfa6e9086e25a526a1d9b777e85c4a53d82b182b3d1813f4f3e6f978e96fb39`，不符即停手报告。
- 备份为 `MesonMmc.cpp.r19`，再用 `D:\caogao\wp9\MesonMmc-v1.7.cpp` 覆盖。
- 同步后自检（四项全过才构建）：sha256 = `57263f04204e20270c75ee47848294586d732429ca77df9c376ef20df06bf15f`；`IODelay(` 计数 = 0；`IOLog("MMC-DIAG` 计数 = 69；`flush_dcache64` 计数 = 3。

## 构建（与第十八轮相同的四步）
- 四步 rc 必须全 0；任一步失败停手，保留完整日志，不要自行改源码。

## 验收门（全过才归档）
- 补丁数 64；status 12/83；组件 0 error。
- libMesonMmc.a 的 MMC-DIAG 字符串 = 69。
- kernel14：51,134,464 B，sha256 与 kernel13（`43414b20…02c7`）不同；json 的 candidate_sha256 与 macho 逐字合。
- strings：`= MesonMmc` = 1、`= NativeRamBlock` = 1、MMC-DIAG = 69。

## 归档与报告
- 归档 `kernel14-prelinked.macho` / `kernel14-prelinked.json` 到 `D:\caogao\wp9\`（与 out 产物 cmp 逐字节合）。
- 报告追加到 `wp9-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 本轮不写卡、不上盒。
