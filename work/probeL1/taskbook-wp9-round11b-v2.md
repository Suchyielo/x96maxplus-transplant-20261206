# WP9 第 11b 轮任务书（修正版 v2）：MesonMmc 编译崩溃二分定位 + kernel7 构建

> 修正说明（相对 10:17 发出的 v1，只改一处）：**去掉 VD 这一步**。
> v1 的 VD 是“v1 只删 `#include <IOKit/IODeviceMemory.h>` 这一行”，
> 但本地两份 XNU 头文件实测：`IOService.h` 第 46 行本身就
> `#include <IOKit/IODeviceMemory.h>`，而 MesonMmc.cpp 第 22 行
> 已包含 IOService.h——删直引后该头文件仍经 IOService.h 被解析，
> 预处理后的翻译单元与 v1 完全相同，VD 必定与 v1 一样崩溃，
> 判别不出任何东西。VC/VB/VE 三个变体不受影响（括号平衡已独立
> 复核，均为 0）。变体包不变，仍用已推送的
> `wp9-round11b-variants.tar.gz`（sha256
> `c1433e71db5da2292d5f67e11076712b73d5ad3dfc101414ffcfd80233de6000`），
> 包里的 VD 文件留在包里不用。

> 背景：第十一轮 clang-24 在解析 MesonMmc.cpp 时 SIGABRT，
> 上层日志只有尾部 3500 字符。本轮先取回完整日志，再用三个
> 预制变体逐个单独编组件（每个几秒），定位触发构造；首个
> 编过的变体即用于全量构建产出 kernel7。变体由 Muse 从
> v1 机械切割生成（段界与内容见各文件），语义差异：
> VC=最小类（仅注册+一行日志）；VB=主机层+卡初始化+根服务
> （无布局层/块设备类）；VE=VB+块设备类+发布线程（无布局层）。

## 1. 材料

`wp9-round11b-variants.tar.gz`（同目录，Muse 已 SCP 至
`D:\caogao\wp9\`），sha256 以随附验哈希为准；内含
`variants/MesonMmc-{VC,VB,VE}.cpp` 三个文件（包里另有 VD 文件，不用）。

## 2. 步骤 0：取回第十一轮完整崩溃日志

把构建树 `UniXNU/build/meson-mmc/compile.log` 原样复制为
`D:\caogao\wp9\component-MesonMmc-full.log`，报告大小+sha256。
（该文件是 build-arm-driver.py 写的完整输出。）

## 3. 步骤 1：二分（按 VC → VB → VE 顺序）

对每个变体：
1. 解压材料包；把变体文件复制到**两处**（同名 MesonMmc.cpp）：
   - 源目录：`~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`
   - 构建树：`~/unixnu-build/UniXNU/drivers/MesonMmc/MesonMmc.cpp`
     （若此路径不存在，用 `find ~/unixnu-build/UniXNU -name
     MesonMmc.cpp` 定位 R11 实际同步位置并报告）
2. 在 `~/unixnu-build/UniXNU` 下运行：
   `python3 scripts/build-arm-driver.py MesonMmc`
   **完整** stdout+stderr 存 `D:\caogao\wp9\bisect-<变体名>.log`
   （不得截断），记录 rc。
3. rc=0 即停：该变体胜出，进步骤 2。rc≠0 换下一变体。
4. 三个全崩（含 VC）→ 停手，报告全部日志，不再往下走。

## 4. 步骤 2：全量构建（仅当某变体胜出）

保持胜出变体在两处位置不变，照第十一轮四步：
defconfig / tree / status / build kernel（日志前缀 r11b），
产物改名 `kernel7-prelinked.macho` / `kernel7-prelinked.json`
放 `D:\caogao\wp9\`。

验收门（同第十一轮）：status 含 MesonMmc 且为 local；补丁
总数 64；build rc=0；strings 门 MMC-DIAG ≥1、MesonMmc 类名
在位（报告计数）；prelink 无 `Missing prelink dependency`；
**kernel7 确切字节数 + sha256 必须报告**。

## 5. 报告（wp9-说明.txt 追加「第 11b 轮」）

- 步骤 0：full.log 大小 + sha256；
- 每个试过的变体：rc + 日志文件名；胜出变体名；
- 若全量构建执行：四步 rc、补丁数、strings 计数、kernel7
  大小+sha256、json sha256、prelink.log 全文照录；
- 中途任何一步异常即停手报告，不改代码、不换变体顺序、
  不重试。
