# WP9 第 11d 轮任务书：crc32 修复 + 告警口径 + kernel7 构建

> 11c 结果：包含路径修复生效（无 fatal、无 SIGABRT），剩 13 个
> error：12 个 -Wmissing-designated-field-initializers 全部来自
> XNU 自有头文件的宏展开（vm_kern.h / IOLib.h / OSValueObject.h
> 及本文件两处 OSDefineMetaClassAndStructors 行）——本文件源码
> 没有任何指定初始化式，该告警是 clang-24 新增、XNU 头文件
> 写就时并不存在；处理口径（Muse 定）：仅对 MesonMmc 组件
> 加 -Wno-missing-designated-field-initializers，与脚本既有的
> 同类抑制（-Wno-c99-designator 等）同理，不动其他组件。
> 另 1 个是真源码错误：MesonMmc.cpp:449 的 crc32 调用少传
> 第三个参数，Muse 已修（v1.1，与 v1 仅一行之差）。
> 发送前 Muse 已按防自证清单 E 节复核：脚本两处实体与
> Muse 镜像哈希一致（锚点行有效）；v1.1 过调用点↔定义
> 元数机械核对与 IOLog 格式参数计数核对（0 问题）；MesonMmc
> 目录条目的 build 规格只有 build-arm-driver.py 一步，无
> bindings 类附加步骤。

## 1. 材料

`wp9-round11d-src.tar.gz`（Muse 已 SCP 至 `D:\caogao\wp9\`），
内含 v1.1 `MesonMmc.cpp`，文件 sha256：
`632ab87ab1e932fd6dd5d621d2cc759602818db27bcf927cd951e7eef00d3ac3`

## 2. 换源码（双重门）

解压后把 v1.1 复制到 `~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`：
- sha256 必须等于上面给出的值；
- 与 stage-r11 保存的 v1 做 diff：**有且仅有一行不同**——
  第 449 行 `crc32(scratch, count * 128)` →
  `crc32(scratch, count * 128, false)`。
任一门不过即停手报告。

## 3. 脚本加告警抑制（两处实体，同 11c 的两个文件）

1. 两处 build-arm-driver.py 各先备份（后缀 `.r11d`）。
2. 在每个文件中，于 `if component=='NativeOfflineGPU':`
   这一行**之前**插入两行（原样，含缩进）：
   ```
   if component == 'MesonMmc':
       command += ['-Wno-missing-designated-field-initializers']
   ```
3. 验证：与各自 `.r11d` 备份 diff 应只有这 2 行新增；且 11c
   的名单行仍含 `'MesonMmc'`（grep 确认）。

## 4. 单独编组件（先行门）

同 11c 步骤 3：在构建树根运行
`python3 scripts/build-arm-driver.py MesonMmc`，无论 rc 立即
把 compile.log 复制为 `D:\caogao\wp9\component-MesonMmc-r11d.log`
并报告大小+sha256。成功判据：rc=0 且输出含
`MesonMmc: -Werror build and` … `object audit passed`。
rc≠0 → 停手，报告首个 error 原文，不做全量构建。

## 5. 全量构建（仅当步骤 4 通过）

照第十一轮四步：defconfig / tree / status / build kernel
（日志前缀 r11d；tree 后 grep 复核 tree 层脚本两处改动都在）。
产物改名 `kernel7-prelinked.macho` / `kernel7-prelinked.json`
放 `D:\caogao\wp9\`。

**日志保全（通用条款，优先于停手）**：任何一步 rc≠0，停手
报告之前，先把该步的完整日志原样拷到 `D:\caogao\wp9\`；
若失败发生在 build kernel 步内，另把该次的
`build/meson-mmc/compile.log` 拷为
`component-MesonMmc-r11d-full.log`（防被后续运行覆盖）。
11b 的教训：上层日志只保留尾部，完整日志才是诊断依据。

验收门（同第十一轮）：status 含 MesonMmc 且为 local；补丁
总数 64；build rc=0；strings 门 MMC-DIAG ≥1、MesonMmc 类名
在位（报告计数）；prelink 无 `Missing prelink dependency`；
**kernel7 确切字节数 + sha256 必须报告**。

## 6. 报告（wp9-说明.txt 追加「第 11d 轮」）

- v1.1 的 sha256 与对 v1 的 diff 结果；脚本 diff 结果；
- 步骤 4：rc、成功行原文、r11d.log 大小+sha256；
- 若全量构建执行：四步 rc、补丁数、strings 计数、kernel7
  大小+sha256、json sha256、prelink.log 全文照录；
- 异常即停手报告，不改其他代码、不重试。
