# notes/76 — b20 结果：写路径全通、persona 完成；keybag 旁路在上游探针里

日期：2026-12-03。输入：probeL1b20.log 原件（86,776 B /
89540e05…，Muse 验）；UniXNU scripts/probe-keybag-bypass.py
（上游离线探针，全文读）。

## 1. b20 结果

- fsck 越过（b19 停点未复现，定性为偶发）；bulk 终行
  reads=48128 / blocks=6,134,066；40 个 boot task 跑到
  tzinit 与 `Cache sent to launchd successfully`——历轮
  最远。
- **写路径判据全通**：device is not ready = 0；
  persona 全过（System/Default/Personal/Universal 创建
  + DONE UMD_INIT）；Failed to atomically write = 0；
  Read-only = 0。**2 GiB 稀疏写路径 device-verified**。
- 唯一失败项：keybag 仍 FATAL（systembag.kb 建不出），
  但与 b15/b18 一样只是宣告 recovery、未真复位，
  启动全程越过它继续。

## 2. keybag 机制（上游源码给出正解）

- b20 的 MKB 段与 b18 逐字同形，关键行：
  `MKB_INIT: dt = -8, bootarg = 0`——它在查一个
  boot-arg，我们没给。
- 上游 probe-keybag-bypass.py（离线 QEMU/HVF 探针，
  目标就是这条路径）写明：启动参数
  **`-apfs_shared_datavolume`** 使 keybagd 走
  「无系统 keybag 允许名单」路径：判据输出为
  `bootarg = 1`、`MKB_INIT: No system keybag loaded.`、
  `****** DONE MKB_INIT ****`，且不得出现 FATAL /
  REBOOTING。上游对该路径的定性：无 SEP/keybag 的
  设备走此路，不伪造密钥（脚本结尾自述
  sep_or_system_keybag_present: false）。
- 即：无工效擦除存储（no-effaceable-storage）时，
  MKB 建不了真 systembag；生态的正解不是造假文件，
  而是这个官方 boot-arg 旁路。与本板形态（无 SEP、
  Data 为 RAM 盘）正合。

## 3. b21 设计（纯套件轮，单变量）

- 唯一变量：payload unixnu.toml 的 args 追加
  `-apfs_shared_datavolume`（DarwinBoot 命令行随之
  变化，任务书同步）。kernel21、packed ADT、2 GiB
  种子、userdata 不变。
- 判据：MKB 段出现 bootarg = 1 / No system keybag
  loaded. / DONE MKB_INIT；FATAL = 0、REBOOTING = 0；
  其余全序复现（40 任务、tzinit、Cache sent）。
- 上游 fixture 另有 keybags/backup 目录一节——本轮
  不动种子（单变量）；若旁路过了仍有目录类报错，
  再作下一变量。

## 4. 参考资料

- probeL1b20.log（MKB 段 1152-1165、任务序、尾段）；
  UniXNU scripts/probe-keybag-bypass.py 全文（重点
  docstring、:56 的 --kernel-extra-args、:105-118 的
  判据组与结果字典）；notes/74/75（写路径前情）。
