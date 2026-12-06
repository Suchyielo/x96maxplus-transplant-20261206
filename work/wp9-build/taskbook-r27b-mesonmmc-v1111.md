# R27b 任务书：MesonMmc v1.11.1 修正重建 kernel22

> 前提：R27 因 `absToMs()` 里 `mach_timebase_info` 在本树的 C++ 引用形参不编译而停（1 error，其余全部编译通过）。修正版 v1.11.1 只改该函数体：改用 `<kern/clock.h>` 的 `absolutetime_to_nanoseconds`（头文件原本已包含）。与 v1.11 的 diff 仅此 5 行；MMC-DIAG 仍 76 处；其余设计不变。
> 路径更正：真实源组件是设备仓库同级的 `~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`（local.toml 指定），R27 书里的 `UniXNU/drivers/...` 只是 tree 同步目标——以本轮实测为准。

## 材料
- `D:\caogao\wp9\MesonMmc-v1.11.1.cpp`：59,876 B，sha256 `790ead2698cad5ccb0867f9699c4c2232830b9ee14ac39f690a001f7bcdbd2c8`（聊天附件交付；落地先验哈希）。

## 步骤（WSL，root，~/unixnu-build）
1. 现场确认：`MesonMmc-x96maxplus/MesonMmc.cpp` 应为 v1.11（`cdfe558d…`）、`MesonMmc.cpp.v110bak` 在位；不符即停、回报实测。以 v1.11.1 覆盖源文件，验哈希 = `790ead26…`（不再另设备份，v1.10 备份已在位）。
2. 构建：与 R27 完全同路——导出 `XNU_OWNER_DATA_VOLUME_UUID=64C39613-5089-4773-814D-D29709CA3200` 后 `./unixnu build kernel -D ../UniXNU-x96maxplus`；tree 同步后 MesonMmc.cpp 应为 v1.11.1 哈希，不一致即停。
3. 验收门（全过才归档，同 R27）：
   - 构建 rc=0；`owner-data-volume.h` 三行断言同前。
   - 未剥离产物 strings 含 `MMC-DIAG: wd reads=` 与 `watchdog thread start failed` 各 ≥1；MesonMmc 目标产物 `MMC-DIAG` 计数 = **76**。
   - kernel22 ≤ 54,908,928 B。
4. 归档：**kernel22**（macho + json），与 out 产物 cmp 逐字一致；kernel16–kernel21 不动；产物放 `D:\caogao\wp9\`。

## 报告
- 追加到 `wp9-说明.txt`（保留前缀链，报告新总长与新 sha256）：源替换哈希、构建 rc、门结果、kernel22 大小与 sha256、json candidate 字段。
- 本轮不上盒、不写卡。
