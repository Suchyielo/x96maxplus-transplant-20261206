# notes/62 WP12c-4 预研：Data 种子链与「无 Mac」约束

> 用途：WP12c-4（Data 种子）开工前的范围与约束记录。读物：
> 上游 scripts/prepare-owner-data-fixture.py、make-data-seed.py、
> seed-data-grow.py 的头部与用法，docs/porting/macos.md 的
> data.dbr 交付段，gtaxllte 设备记录的 storage 区。
> 2026-12-02 晚 Muse 本地预研（未动手制作）。

## 1. 种子链的形状（上游已证路径）

- prepare-owner-data-fixture.py：从已挂载的原版 OS 镜像取
  /private/var 模板，hdiutil 造 32 MiB APFS 卷（OwnerData）。
- make-data-seed.py：把模板种进种子卷并 packed_ramdisk 打包
  （DBRDISK1 格式）；种子是**安装态**，后续构建必须复用同一份
  data.dbr（UUID/事务元数据即安装身份）。
- seed-data-grow.py：diskutil apfs resizeContainer 把容器长到
  目标尺寸后重新打包（只留非零页，体积仍小）。
- 交付：payload 的 data ramdisk 槽（--data-ramdisk / board 的
  data_ramdisk）——正是我们载荷里 data.img 的位置；我们的 ADT
  生成时 data=True，RAMDisk 映射已在位。WP12c-4 的产物即
  替换桩盘 data.img 的那一份 .dbr。

## 2. 约束：整条链是 macOS 主机工具（hdiutil/diskutil）

- fixture 与 grow 两步都 shell 出 hdiutil/diskutil 做 APFS
  创建/扩容——gtaxllte 的主机是 Mac。**我方没有 Mac**：
  Muse VM（Linux）与 lingling（Windows/WSL）都跑不了这条链；
  Linux 侧 APFS 工具以只读为主，无成熟的 APFS 创建工具。
- 候选路线（待 b11 结果出来后按需选型，本轮不定）：
  a. 设备侧首启自建 Data（内核/首启流程能否在无种子时自建，
     待 b11 推进量证据）；
  b. 手工构造最小 APFS Data 容器（我方已有 APFS 只读解析
     积累：work/ipsw/apfs_volumes.py；写侧是硬活，量级待估）；
  c. 借 Mac 环境跑原链（用户侧资源问题，不默认成立）。
- gtaxllte 的 Data 卷 UUID（76BACD4A-…）是其安装身份，我方
  种子将有自己的 UUID，不照抄。

## 3. 与 b11 的关系

b11 不带 Data 种子（载荷仍是桩 data.img，且 root-matching
优先于桩——notes/60 §2）。b11 的推进量会告诉我们无 Data 时
内核停在哪：若停在 Data 查找处，WP12c-4 的需求即被真机
证据钉死，再按 §2 选型。

## 4. 补记（2026-12-02 晚）：约束解除——lingling 是双启动黑苹果

- 老板告知：lingling 装有黑苹果，可关机切换到 macOS 工作。
  §2 的路线 c 因此落地：种子链可在 lingling 的 macOS 侧跑
  （hdiutil/diskutil 为真 macOS 工具；OS 模板来源可由 macOS
  原生挂载我方已解码的 OS raw APFS 容器取得）。
- 使用纪律：macOS 会话要攒批——把所有 macOS 独占工作（种子
  fixture + 打包 + 扩容，及届时其他 Mac-only 工具活）打包成
  一次会话的任务书再切换，不为单件小事重启切换。
- 时机不变：仍待 b11 推进量证据（无 Data 时内核停在哪）后
  再排 macOS 会话；b11 不受此影响。
