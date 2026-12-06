# notes/74 — b18 结果：Data 卷可挂不可写——根因是缺持久存储后端

日期：2026-12-03。输入：probeL1b18.log 原件（68,083 B /
a27f3b40…，Muse 验）；unixnu.com 指南 userdata 页与
RamBlock 组件页；UniXNU 仓库脚本（make-data-seed.py、
seed-data-grow.py）；RamBlock 分叉源码 NativeRamBlock.cpp
（上游设计，分叉仅加诊断）。

## 1. b18 结果要点

- b17 的中途静默**未复现**：同一镜像越过 reads=16384
  继续推进，bulk 终行 reads=28672 / blocks=5,950,874；
  hello, launchd 出现；mount-phase-1/2、fixup-mobile-tmp
  通过（/private/var/mobile/tmp 已存在——Data 卷内容
  被读到）。b17 事件定性为偶发，机制未核，列观察项。
- keybag 仍 FATAL；persona 阶段 disk5 共 18 行
  `device is not ready`；UMD_INIT 最终停在
  Allocating kernel persona (PersonaID:100)。

## 2. 根因链（逐环原文）

- NativeRamBlock.cpp:396-405：packed 种子按逻辑大小
  分流——`logical > 0x80000000`（2 GiB）走 **big 路径**
  （只导入非零页作种子读源）；≤2 GiB 走 sparse 路径
  （全页表入 RAM，写落 RAM 页）。
- :491-515：big 且非 direct 时，**读**由种子回答，
  **写一律 kIOReturnNotReady**（注释自述：store 未挂
  前「writes wait」）。APFS 把该错误打印为
  `disk5: device is not ready`。
- direct 模式靠 attachStore()（:214-253）：它调用板级
  弱符号 `native_ufs_store_*`（持久存储窗口，页对页
  影子：PersistOverlay.h:47 windowBlocks = 1 + 位图 +
  pages，8 GiB Data 需 ~8 GiB 窗口）。**本板无人提供
  这组回调**（mode=0，整段跳过）——b18 日志中无任何
  persistent store 打印，与此吻合。于是 8 GiB 种子
  永远停在种子模式：可读、不可写。
- 后果链：Data 卷挂载成功（读路径完好，spaceman 扫描
  与 fixup 检查都过），但任何真实写入（keybag 建
  systembag、persona 落盘、日志）都在设备层失败。
  keybag 的 ENOENT 字面与之自洽：种子里 **keybags
  目录存在**（Muse 展开种子原始区段字符串扫描：
  keybags 命中 2 处，与 mobile/containers 同在卷元
  数据区；systembag.kb 正确缺席）——建文件的事务
  因写失败回滚，MKB 以 ENOENT 呈现（此映射一环
  未核，根因覆盖整簇症状）。
- 8 GiB 这个尺寸是我定的（当时按指南 §4 的持久布局
  逻辑推荐）：指南的世界里 Data 背后有真存储
  （grow --auto 的公式还专门扣掉 store 的头与位图），
  本板没有这层，尺寸把驱动推进了不可写分支。

## 3. 修复方向（两条，取舍明确）

- **A（本轮取）：种子缩到 2 GiB**——恰在阈值上
  （`>` 严格大于，2 GiB 不算 big），走 sparse 路径，
  写落 RAM 页，本次开机内完全可写。代价：Data 不
  跨开机持久（每次开机从种子重新导入）——bring-up
  阶段可接受，明示为阶段性形态。缩种子保留卷 UUID
  （grow 工具同理），**kernel21 不用重建**，纯套件轮。
  工具：seed-data-grow.py 只许长大（:152-156 两道
  守卫：3..1024 GiB 且 target>logical），需会话版
  shrink 脚本（同流程改守卫 + resizeContainer 显式
  尺寸 + 截断后打包），已备（work/wp12c/
  shrink-data-seed.py）。
- **B（立项待后）：MMC 持久 store**——在 TF 卡空闲
  ~21 GB 里划 store 窗口，实现 native_ufs_store_*
  六回调（MesonMmc 供块 IO + GPT store 分区 +
  gpt_check 语义）。这是 Data 真持久的正路，也是
  阶段 4 的前置，单独立项（WP12c-5），不在本轮。

## 4. 预判表销账（notes/71 §4，终局）

| # | 预判 | 结果 |
| --- | --- | --- |
| 1 | data_prepare 到 stage 4、无 panic | **命中**（b17） |
| 2 | keybag 过关（种子建了 keybags 目录） | **未命中**：目录在、仍 FATAL——真因是设备层写拒绝，非文件缺失；我的依据链漏了驱动的尺寸分流 |
| 3 | fstab 报错行出现且非致命 | **命中**（×2，启动续行） |
| 4 | BindFS factorydata 报错持续 | **命中**（×2，非致命） |
| 5 | phase-2 不硬要嵌套卷 | **命中**（phase-2 正常跑） |
| 6 | keybag 后继续推进、停在某服务 | **方向命中**（停在 persona/UMD） |

6 项中 5 命中、1 未命中（#2 的根因归属错）。

## 5. 参考资料

- probeL1b18.log（keybag 1058-1075、not-ready 1104-
  1205、persona 尾段）；probeL1b17.log（对照）；
  unixnu.com/zh/guide/userdata §4、unixnu.com/
  drivers/ram-block（Direct mode 段）；
  NativeRamBlock.cpp:39-56、:205-262、:396-432、
  :491-530；PersistOverlay.h:47；
  make-data-seed.py:60-100（keybags 等目录创建 +
  grow 调用）；seed-data-grow.py 全文（196 行）；
  种子原始区段字符串扫描（Muse 本地，extents
  1,077,248 B 非零）。
