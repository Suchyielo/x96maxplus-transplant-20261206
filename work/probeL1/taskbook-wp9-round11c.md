# WP9 第 11c 轮任务书：修包含路径 + 恢复 v1 + kernel7 构建

> 根因（11b 完整日志已证）：`IOKit/storage/IOBlockStorageDevice.h`
> 不在 MesonMmc 的编译包含路径里——build-arm-driver.py 只给
> 名单内组件追加 `-I build/storage-abi/include`（该头文件实际
> 存在于彼处），MesonMmc 不在名单。缺头文件使 IOBlockStorageDevice
> 成为 invalid decl，clang 在对其求类型特征时触发断言 SIGABRT。
> 四个变体同死于此，与源码构造无关。本轮：给名单加 MesonMmc、
> 恢复 v1、先单独编组件验过、再全量构建。

## 1. 恢复 v1 源码

把 `stage-r11/` 保存的 v1 复制回
`~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`（构建树
drivers/MesonMmc 是指向此处的符号链接，只需恢复这一处）。
恢复后验 sha256，必须等于：
`624b09f0a17231e7a1679fec679ccb762736f97bfb212d74a86957e65b8eae57`
不等即停手报告。

## 2. 给 build-arm-driver.py 的名单加 MesonMmc

1. 用 find 定位 `~/unixnu-build` 下全部 build-arm-driver.py
   实体文件（符号链接不算，报告实际路径与数量）。
2. 每个实体文件先备份（后缀 `.r11c`），再做**一处**文本替换：
   - 原文：`if component in ('NativeVirtioBlock', 'NativeRamBlock', 'NativeUfs'):`
   - 改为：`if component in ('NativeVirtioBlock', 'NativeRamBlock', 'NativeUfs', 'MesonMmc'):`
3. 替换后 grep 验证：该行含 `'MesonMmc'` 且全文件仅此一处
   改动（与备份 diff 应只有这一行）。

## 3. 单独编组件（先行门）

在构建树根（R11 实际运行 build-arm-driver.py 的那一层，
即 out/.../tree）运行：
`python3 scripts/build-arm-driver.py MesonMmc`
- 无论 rc 多少，**立即**把该次的 `build/meson-mmc/compile.log`
  复制为 `D:\caogao\wp9\component-MesonMmc-r11c.log`（防后续
  构建覆盖），报告其大小+sha256 与命令 rc。
- 成功判据：rc=0 且输出含
  `MesonMmc: -Werror build and` … `object audit passed`。
- rc≠0 → 停手，不做全量构建，报告完整日志要点（首个 error
  行原文）。

## 4. 全量构建（仅当步骤 3 通过）

照第十一轮四步：defconfig / tree / status / build kernel
（日志前缀 r11c；注意 tree 步骤会重新同步脚本——若步骤 2
改的是检出层 scripts 而 tree 层是实体副本，tree 后再 grep
验证 tree 层该行仍含 'MesonMmc'，不在则报告并停手）。
产物改名 `kernel7-prelinked.macho` / `kernel7-prelinked.json`
放 `D:\caogao\wp9\`。

验收门（同第十一轮）：status 含 MesonMmc 且为 local；补丁
总数 64；build rc=0；strings 门 MMC-DIAG ≥1、MesonMmc 类名
在位（报告计数）；prelink 无 `Missing prelink dependency`；
**kernel7 确切字节数 + sha256 必须报告**。

## 5. 报告（wp9-说明.txt 追加「第 11c 轮」）

- v1 恢复后 sha256；被改脚本的路径清单与 diff 行；
- 步骤 3：rc、成功行原文、r11c.log 大小+sha256；若有
  -Werror 报错，首个 error 原文照录；
- 若全量构建执行：四步 rc、补丁数、strings 计数、kernel7
  大小+sha256、json sha256、prelink.log 全文照录；
- 异常即停手报告，不改其他代码、不重试。
