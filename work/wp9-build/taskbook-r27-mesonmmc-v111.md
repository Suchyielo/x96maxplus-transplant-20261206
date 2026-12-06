# R27 任务书：MesonMmc v1.11（看门狗）构建 kernel22

> 前提：b17/b19/b21 三例 launchd 期流式读静默停顿，停点迁移。读码已确认本驱动全轮询、无中断在途请求；静默点只可能在锁等待 / writeBytes / 上层不再发请求三处（notes/78）。v1.11 只加观测：每窗口 stage 打点 + 5 秒看门狗心跳行。传输路径零改动。defconfig 不动（六个 owner 旗标已全开）。

## 材料
- `D:\caogao\wp9\MesonMmc-v1.11.cpp`：59,722 B，sha256 `cdfe558d94b2bc25a5040723eb2be66b3768f532f48a07154751453345d706ad`（Muse 已备，聊天附件交付；落地先验哈希，不符即停）。

## 步骤（WSL，root，~/unixnu-build）
1. 备份：`UniXNU/drivers/MesonMmc/MesonMmc.cpp` 现版应为 v1.10（sha256 `d04f390781c26094a4812f812be22dc7cfe8c57aa12e4bf710a4b5969391c522`），不符即停、回报实测。备份为 `MesonMmc.cpp.v110bak` 后以 v1.11 覆盖，验哈希 = `cdfe558d…`。
2. 主机预检：对构建树跑 `check-native-data-mount-path.py`（已修复版，sha256 `2cf5e68c…`），期望 9/9 PASS（本轮改动不在其范围，属例行回归门）。
3. 构建：导出 `XNU_OWNER_DATA_VOLUME_UUID=64C39613-5089-4773-814D-D29709CA3200`，跑基线脚本（源仓库本 + 树内同步本，与 R26 同路）。构建中若 tree 内 `drivers/MesonMmc/MesonMmc.cpp` 与源仓库本哈希不一致，停下回报（同步异常），不要手工摆平。
4. 验收门（全过才归档）：
   - 构建 rc=0；`owner-data-volume.h` 三行断言同 R26（DATA/CACHE/ROOT UUID）。
   - 新内核（未剥离产物）strings 含 `MMC-DIAG: wd reads=` 与 `watchdog thread start failed` 各 ≥1；MesonMmc 目标产物中 `MMC-DIAG` 打印点计数 = **76**。
   - 硬顶：kernel22 ≤ 54,908,928 B（期望略大于 kernel21 的 51,163,136 B）。
5. 归档：新内核存为 **kernel22**（macho + json），与 out 产物 cmp 逐字一致；kernel16–kernel21 不动。产物放 `D:\caogao\wp9\`。

## 报告
- 追加到 `wp9-说明.txt`（保留前缀链，报告新总长与新 sha256）：含源替换前后哈希、预检结果、构建 rc、门结果、kernel22 大小与 sha256、json 的 candidate 字段。
- 本轮不上盒、不写卡。
