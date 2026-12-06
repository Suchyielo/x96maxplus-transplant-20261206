# notes/16 — DarwinBoot 载荷契约研读与集成设计（阶段 2 后半）

日期：2026-11-30。证据 E0039、结论 F0030。
阅读范围（逐字）：UniXNU 克隆 `drivers/DarwinBoot/` 的 DarwinBoot.c（1192 行全）、
PackedRamdisk.h、DarwinBoot.inf/.dsc、README.md；`package/UniXNUPkg` 的
Include/Protocol/UniXNULoader.h、Library/UniXNULib/Boot.c（RunXnu/UniXNUBootEntry）；
`scripts/probe-darwinboot-xnu.py` 的载荷组装段。用了 DarwinBoot/AGENTS.md 的
阅读指引（该目录 house rules：源码为准、Test/ 是契约的一部分）。
用途：定阶段 2 后半的集成方式与探针 E 的成功判据（里程碑 4：DARWINBOOT 行）。

## 1. 拉起方式（契约链）
- DarwinBoot 是 **UEFI_DRIVER**（FILE_GUID 1B64AF87-…），入口装
  **UniXNU Loader Protocol**（GUID 0f0a492e-…，Revision 2），装机打印
  `DARWINBOOT: loader v2 installed EL%u`（走 Print，非 DEBUG 通道——不依赖
  PcdUniXNUDebugLevel 掩码，与 UniXNU app 的日志教训不同）。
- 上游流程（QEMU 探针脚本实证）：DarwinBoot.efi 放在载荷卷
  `\EFI\UniXNU\Payloads\` 里，unixnu.toml 用 **[[driver]]** 条目让 app 加载它；
  `type = "xnu"` 的 [[entry]] 被选后，app 的 RunXnu 定位 Loader 协议并调用
  Boot(Request)。**不需要把 DarwinBoot 编进 FD/FDF。**
- Request（app 填）：Volume=条目所在卷；KernelPath=条目 `path`；
  BootArgs=条目 `args`；Ramdisk=条目 `initrd` 文件内容（app 读入内存后传指针；
  xnu 条目不走 LoadFile2 发布）；DeviceTree=条目 `dtb` 派生 FDT（无 dtb 则 NULL）；
  Kexts=条目 kext 清单暂存（可为空）。

## 2. DarwinBoot 的硬性拒绝条件（Boot() 开头，逐条实测自源码）
- KextCount != 0 → 拒绝（本阶段条目不带 kext）。
- DeviceTree != NULL → 拒绝（**xnu 条目不得设 dtb**；设备树由 .adt 旁车提供）。
- **CurrentEL != 4（即非 EL1）→ 拒绝**并打印 unsupported。SEC 入口是 EL2，
  EDK2 的 Sec/PEI 常规会降到 EL1 运行 DXE——装机行 `installed EL1` 即判据。
- Ramdisk 布局非法（见 §4）→ 拒绝。

## 3. 它从卷上读的文件（路径全部由 KernelPath 派生）
设条目 path = `Payloads/kernel.macho`（上游惯例名），则：
| 文件 | 要求 | 形态 |
|---|---|---|
| `kernel.macho` | 必备，≤256 MiB | **裸 Mach-O**：MH_EXECUTE arm64/arm64e，或 MH_FILESET 集合且含 com.apple.kernel 成员（LC_FILESET_ENTRY 校验）；解析 LC_SEGMENT_64 与 LC_UNIXTHREAD 入口；段总跨度 ≤ 窗口−2 MiB |
| `kernel.macho.adt` | 必备，≤16 MiB | **ADT 二进制**，须完整解析至 EOF；/chosen/memory-map 下须有与旁车存在性一致的 16 B 全零槽位：RAMDisk/PackedRAMDisk、TrustCache、GpuAddon、RootPolicies；可选 /chosen/darwinboot-memory-size（默认窗口 256 MiB）、darwinboot-memory-excluded、darwinboot-loader-inputs、darwinboot-memory-outside（均为空表占位，loader 回填） |
| `kernel.macho.trustcache` | 可选，≤16 MiB | **容器**：u32 计数（1–128）+ 计数×u32 偏移表 + 拼接的 trustcache **v2** 本体（每个：+0 版本=2、+20 条目数、总长=24+条目数×24、哈希升序）。有文件则 ADT 必须有 TrustCache 槽，无文件则不得有槽 |
| `kernel.macho.gpuaddon` | 可选，≤64 MiB | 头 NGPUADD2（本阶段不用） |
| `kernel.macho.vroot` | 可选，≤128 MiB | 头 VROOTB01（README 自述未构建未演练，本阶段不用） |

窗口与交接：默认在最大连续 Conventional 内存里分配 256 MiB 窗口，按
kernel 基址在 2 MiB 块内的偏移对齐；布局 = 内核段 → boot_args(rev2) → ADT →
ramdisk → trustcache → addon → policy；回填 ADT 槽位为物理地址对；打印
`DARWINBOOT: ARM64 va=… pa=…`、`command line: …`、`inputs validated; exiting
boot services`，ExitBootServices 后绿条 + DarwinEnter 跳内核入口。

## 4. Ramdisk 两种形态（PackedRamdisk.h）
- 裸形态：任意字节 ≤256 MiB，原样展开（ADT 槽名 RAMDisk）。
- 打包形态：`DBRDISK1` 稀疏格式（版本 1、页 4096、逻辑大小 + (偏移,长度)
  区段表 + 拼接数据）；ADT 槽名 PackedRAMDisk 时保持打包交给内核侧驱动。
本阶段首探针可不带 initrd（Request.Ramdisk=NULL 时 ADT 不得有 RAMDisk 槽）。

## 5. iPadOS 素材 → 本契约的映射（与 notes/15 对表）
- **trustcache 旁车已能字节级复现**：容器(StaticTrustCache 载荷 ‖ Cryptex1
  SystemTrustCache 载荷) 的 sha256 = `7416ca4f…`，与 profile [payload]
  trust_cache_sha256[0] **逐字节一致**（2026-11-30 本地实算，独立神谕式核对：
  容器格式是我从 ValidTrustCaches 反推的，哈希命中 profile 钉子）。
  [payload] 第二个哈希（8900d6a9…）仍未对上任何组合，推测为另一载荷配置
  （如含 Data 卷 cache）的容器，不阻塞首探针。
- kernelcache：IPSW 的是 IM4P+LZFSE 的 Mach-O 集合——DarwinBoot 要的是
  **解开后的裸 Mach-O**，且 profile 的正路是自建内核（notes/15 §4）。
  首探针（里程碑 4）的内核可用 LZFSE 解开的原厂 kernelcache Mach-O 做
  **解析级验证**（DarwinBoot 接受并尝试交接即达标；真进内核属阶段 3，
  原厂 A10X 内核在 S905X3 上交接后行为不在本探针判据内——注意：交接成功
  意味着 ExitBootServices + 跳转，盒子会失去固件控制，预期挂死/无输出，
  拔卡回滚；判据以交接前的 DARWINBOOT 行 + command line 行为准）。
- ADT：须为我方板子自备（上游 make-dt.py 是 QEMU 专用；设备仓各有自己的
  ADT 构造）。首探针用最小合法 ADT：根 + chosen + memory-map 槽位
  （TrustCache 槽，配合 §5 的 trustcache 旁车）+ darwinboot-memory-size 可选。

## 6. 集成（已落地并本地验证，2026-11-30）
- DeviceBuild.py 的 PackagesPath 增加 `$UNIXNU_ROOT/drivers/DarwinBoot`；
  x96maxplus.dsc [Components] 增加 DarwinBoot.inf（**不进 FDF**）。
- 本地 DEBUG 构建成功，产物 `Build/x96maxplusPkg/DEBUG_CLANGPDB/AARCH64/
  DarwinBoot.efi`（36,864 B；PE machine 0xAA64、subsystem 11=EFI boot driver
  ——独立解析核对）。FD 构成不变（FDF 未动）。
- 载荷侧：make_payload 需扩展出 Payloads/ 布局（DarwinBoot.efi +
  kernel.macho + .adt + .trustcache）与新版 unixnu.toml（[[driver]] +
  type="xnu" 条目）——探针 E 的套件工作。

## 7. 还缺（探针 E 之前）
- LZFSE 解码器（解 kernelcache/devicetree 载荷）：Python 生态有 lzfse 包，
  或用 UniXNU 工具链的现成路径（kits/ 内待查）——本地只读检查即可定。
- 最小 ADT 的构造与自验（按 §3 的 AdtNode 规则逐条对照，含独立解析器复核）。
- xnu 条目被选后的 app 日志形态（UNIXNU: xnu: handing off 行）已在 Boot.c
  见到原文，判据可直接引用。


## 更正（2026-11-30，E0042）
§1/§7 预判「装机行 DARWINBOOT: loader v2 installed EL%u 即 EL 判据」在**串口日志**
口径下不成立：DarwinBoot 的全部输出走 Print → ConOut，本平台 ConOut 只有帧缓冲
控制台，串口日志（DEBUG 通道）里一行都看不到——探针 E 第二轮实测装机行与拒绝行
均未出现，而 Boot() 确实已执行并返回 EFI_UNSUPPORTED。EL 判据改为源码闭合
（bootm 入口 EL2 实测 + Sec stay-in-EL2 + 门槛代码），设备侧可观测性由我方分叉的
DbgPrint 镜像补齐（F0033）。
