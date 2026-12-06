# WP9 第十八轮任务书：MesonMmc v1.6 同步 + kernel13 构建

背景（两条定案驱动本轮改动）：(1) b6 取证（E0083/F0065）：
v1.5.2 的 settle 延时调用不返回——本移植的内核延时原语在
驱动上下文中挂死，MMC 路径历次静默都坐落在它的调用点上；
v1.6 删除全部延时调用，改计数式 STATUS 读自旋（spinPause）。
(2) 参考精读（notes/55/F0064）：多块读成功路径补 CMD12、
布局发现整体重试 ≤3 次（坏的是数据、完成信号干净）、窗
口读分块上限 511（512 会把 CMD_CFG 的 9 位 LENGTH 截成
0）。本轮只同步 + 构建，不上机。

材料（Muse 已送达并验远端哈希）：
`D:\caogao\wp9\MesonMmc-v1.6.cpp`，39,004 B，
sha256 `4dfa6e9086e25a526a1d9b777e85c4a53d82b182b3d1813f4f3e6f978e96fb39`。

## 步骤
1. 验材料哈希与上表逐字合；树内现源应为 v1.5.2
   （`4378bf4d…9a28`），备份为 `MesonMmc.cpp.r18` 后覆盖。
2. 同步后源自检（三项全过才继续）：
   - sha256 与材料逐字合；
   - `IODelay(` 出现次数 = **0**；
   - IOLog 的 MMC-DIAG 格式串计数 = **66**（v1.5.2 为 65，
     新增的只有布局重试一行）。
3. 照旧四步：defconfig / tree / status / build kernel，
   rc 全 0；补丁总数 64；status 12/83 不变；组件
   compile.log 无 error。
4. 验收：新 libMesonMmc.a 的 MMC-DIAG 字符串 = **66**；
   kernel13 的 macho 51,134,464 B、sha256 ≠ kernel12
   （`9ffaf728…204f`）；json candidate_sha256 与 macho
   一致；strings `= MesonMmc` = 1、`= NativeRamBlock` = 1。
5. 归档 `D:\caogao\wp9\kernel13-prelinked.macho` / `.json`
   （与 out 产物 cmp 逐字节同），备老板经 Drive 回传。

## 纪律
任一门不过 → 停手报告，不重试、不改其他代码（第十七轮
的停法就是对的）。盒子不上电、串口不开、SD 卡不动。

## 报告
追加 `D:\caogao\wp9\wp9-说明.txt`（前段逐字节保留）：
同步前后哈希、自检三项、四步 rc、补丁数、lib 计数、
kernel13 双哈希与 strings 计数、归档 cmp 结果。
