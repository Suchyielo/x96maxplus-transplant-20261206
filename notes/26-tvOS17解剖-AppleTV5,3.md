# notes/26 — tvOS 17.6.1 (21M80) IPSW 解剖（阶段 4 输入）

日期：2026-11-30。证据 E0051、结论 F0042。
用途：为阶段 4 的 tvOS profile 自研提供对表素材——tvOS 的取材形态与
iPadOS profile 的差异、内核版本代差、prelink 根组件的覆盖度。
素材在 `work/ipsw-tvos/`（IPSW 本体 + extract/）。解剖由子任务执行，
关键值经 Muse 本地独立复核（整包 SHA1、切片 sha256、XNU 版本串、
roots 计数与缺失项）。

## 1. 目标与身份验证
- 目标：`AppleTV5,3_17.6.1_21M80_Restore.ipsw`（Apple TV HD，A8）。
  选它的原因：**AppleTV6,2（4K 一代，A10X）从未发布 restore IPSW**
  （TheAppleWiki 的 17.x 固件表对全部 4K 型号无下载 URL——无恢复口、
  仅 OTA）；tvOS 17 唯一的 restore 包就是 5,3 的。最终目标 tvOS 17.6.1
  的决策见 DECISIONS.md 第三条。
- 下载：ipsw.me v4 API 给出的 Apple CDN 原址，4,424,225,091 B；
  SHA1 `1e7142d8873573d6842020eef11f883da7ed53e1`（与 TheAppleWiki 一致）；
  整包 sha256 `70bbedb79fe5c61a4beacf6346131f4979944bf097143cb786246df847b3066d`。
- 身份：BuildManifest 唯一身份 AppleTV5,3 / j42dap，ProductVersion 17.6.1，
  BuildTrain StarlightG，`Ap,Target` = J42dAP。
- **更正（对解剖任务书与先前口头口径）**：A8 的芯片号是 **t7000：
  ApChipID 0x7000、ApBoardID 0x34**（BuildManifest 顶层字符串 +
  Restore.plist DeviceMap 的 CPID 28672 / BDID 52 / Platform t7000 三处
  一致）。任务书里写的 0x8003 是 Muse 的笔误，实物为准。

## 2. 取材四件——实测形态（与 iPadOS 的差异是重点）
| 组件 | IPSW 内路径 | 大小 | IM4P | 载荷形态 |
|---|---|---|---|---|
| KernelCache | `kernelcache.release.j42d` | 20,016,807 B | krnl（desc 与 iPad 同：KernelCacheBuilder_release-2674.140.2） | **comp/LZSS 容器**（0x180 头 + LZSS 流 + 零填充），非 LZFSE |
| DeviceTree | `Firmware/all_flash/DeviceTree.j42dap.im4p` | 16,598 B | dtre | LZFSE → ADT 98,068 B（sha256 52cc59ed…） |
| StaticTrustCache（OS） | `Firmware/092-02374-083.dmg.trustcache` | 27,911 B | trst | 裸 trustcache **v2**，1,161 条 |
| Cryptex1,SystemTrustCache | — | — | — | **不存在**：A8/t7000 早于 cryptex 设计，包内无此组件 |
- 另有 recovery OS 的 trst（222 条）与两份 ramdisk 的 **rtsc（v1）**
  trustcache——tvOS 的信任缓存组合比 iPadOS 多一档 v1。
- kernelcache 三重校验解开（长度/adler32/Mach-O 魔数）：**裸 Mach-O 64**
  （无 fat 包装，与 iPad 的"LZFSE→fat 单切片"不同），MH_EXECUTE，
  基址 0xfffffff007004000，__PRELINK_* 段齐全。
  切片本体：40,861,696 B，sha256 `73e00ce544943f48fcdd6a929bbc4128fabf88dc68bba339c560be32aee7fa5b`。

## 3. 关键数据：XNU 版本
切片内版本串（Muse 本地亲验）：
`Darwin Kernel Version 23.6.0: Fri Jul 5 17:42:05 PDT 2024; root:xnu-10063.143.1~1/RELEASE_ARM64_T7000`
→ tvOS 17.6.1 的内核是 **xnu-10063.143.1**，与 iPadOS profile 钉的
10063.141.1 **同代（10063.14x / Darwin 23.6.0）**，只差两个补丁修订。
阶段 4 建 tvOS profile 时，xnu 钉版或取 143.1、或先验 141.1 的补丁
系列能否干净落在 143.1 源码上——代差小，无跨代跳跃。

## 4. prelink 根组件覆盖度
- 我方 board.toml [kernel.prelink] roots 实为 **31** 条（任务书写的 34
  是 Muse 的计数错误，一并更正）。
- tvOS kernelcache 的 __PRELINK_INFO 共 164 个唯一 bundle ID
  （extract/prelink-kext-ids.txt；该代 __info 是无 XML 头的 dict 片段
  且有一处空 `<integer>` 怪癖，ID 以 CFBundleIdentifier 模式提取，
  缺失项另以原始字节计数复核）。
- **29/31 在 tvOS 侧存在**。缺失两条：
  - `com.apple.iokit.IOGPUFamily`：全切片 0 出现——t7000 是 PowerVR
    图形栈，本就没有 IOGPUFamily（IOGraphicsFamily 亦为 0）。
  - `com.apple.iokit.IOStorageFamily`：字符串在切片他处出现 16 次
    （依赖引用），但不是 __info 里的预链接条目——t7000 上它不预链接。
- 含义：阶段 4 的 tvOS profile 不能照抄 iPadOS 的 roots 表，至少
  GPU 与存储两族要按 tvOS 实物调整；其余 29 条可复用。

## 5. 包布局差异（清单级）
- zip 成员 31 个（iPad 包 72 个）；单板身份（j42dap）。
- OS dmg `092-02374-083.dmg` 4,107,730,643 B，带 .mtree/.root_hash
  伴随文件；recovery-system dmg 139,607,742 B；RestoreRamDisk 两份
  88–90 MB。OS dmg 内部未打开（与 notes/15 同口径，留阶段 4）。

## 6. 还缺
- AppleTV6,2（A10X）的 OTA 包路线：若阶段 4 需要 A10X 的 tvOS
  kernelcache 本体（与我方 SoC 同芯片），走 ipsw.me 的 OTA 目录 +
  pbzx 解包，本轮未动。
- tvOS profile 的 [adt]/[ipsw] 段设计、trustcache 组合（无 cryptex 时
  DarwinBoot 侧容器如何拼）——阶段 4 的设计议题。
