# 探针 C 第一轮判读与 FV 解压故障定位

- 编制：2026-11-30。证据 E0032、结论 F0023。日志：`logs/serial-20261130-probec.log`（md5 `e224ac34…`）、`logs/serial-20261130-probec-los.log`（回滚验证）。

## 1. 第一轮结果（逐项对验收口径）

| 项 | 结果 |
| --- | --- |
| lingling 确认构建 | ✅ FD 8,388,608 B / img 282,624 B，与本机逐字节同尺寸（WP2–WP4 内容第二环境复现） |
| cfgload 链 + bootm | ✅ 脚本两段照常；`Uncompressing Kernel Image ... OK`；`kernel loaded at 0x01080000, end = 0x018800c0`——**notes/04 §7 的 MB 级跨度检查项关闭**；ramdisk 落 d3e4b000（5 B）、FDT 落 0x1ffe5000，均与设计一致 |
| SEC 运行 | ✅ 横幅（含我方 SMBIOS 板名）、`MMU: 25 regions`、`MMU: enabled`、内存/平台 HOB Success、HOB 57→61 条、四个构造函数（debug/guided-section/mmu/lzma）全过 |
| FV 解压 | ❌ `SEC: FV decompressed (Not Found)` 后停住，无复位 |
| 回滚 | ✅ 拔卡后 LOS 正常启动 |

即：**第 1 层交接、BootShim、SEC 入口、WP2 内存图（活 FDT 交集）在真机全部成立**；故障只剩一处，且在主机侧可完全定位（下节）。

## 2. 根因定案（源码逐字 + 产物解析双向排除）

- SEC 流程（Sec.c:195）：`DecompressFirstFv()` → PrePiLib 实现：`FfsAnyFvFindFirstFile(EFI_FV_FILETYPE_FIRMWARE_VOLUME_IMAGE, …)` 在 **HOB 列表里的 FV HOB** 中找 FV_IMAGE 文件，找到才 `FfsProcessFvFile` 解压。Not Found = 没有 FV HOB 可搜（或卷内无此文件）。
- 产物侧排除：本机解析 FVMAIN_COMPACT.Fv 的 FFS 步行——Sec 文件在 0x48（类型 0x03、长 0x10FB8），下一文件恰在 0x11000 且类型 **0x0B（FV_IMAGE）**、长 0x3AEBE，结构无误；构建报告中 PcdFvBaseAddress=0x40000000、PcdFvSize=0x800000 正确；我方 FDF 的 FVMAIN_COMPACT 段与 sheng 逐字同（diff 仅 FvNameGuid 与 FVMAIN 内容差异）。
- 发布侧命中：FV HOB 由 `PlatformPeim()` 发布——树内默认实现 PlatformPeiLibNull（SiliciumPkg.dsc.inc:195 的默认映射）的全部内容就是 `BuildFvHob(PcdGet64(PcdFvBaseAddress), PcdGet32(PcdFvSize))`。我方 Sm1Pkg.dsc.inc 把 PlatformPeiLib 覆盖为 WP1 桩（只 `return EFI_SUCCESS`），其注释写着"有消费者时再长"——而消费者（DecompressFirstFv）从一开始就无条件存在，是 WP1 时对 SEC 流程的理解缺口（当时读 Sec.c 只记了流程次序、没追 DecompressFirstFv 的实现）。**这是 Muse 的准备疏漏，与 WP1 三轮同类：参考实现的默认件被自研桩替换时，没有逐件核对默认件的实际职责。**

## 3. 修复（已实施、主机验证）

- `Silicon/Amlogic/Sm1Pkg/Library/PlatformPeiLib/PlatformPei.c`：改为发 FV HOB（与 Null 版同构，注释记明来由）；INF 补 [LibraryClasses] PcdLib/HobLib、[FixedPcd] 两项 FV PCD、[Packages] 加 ArmPkg.dec。
- 本机 DEBUG 构建成功（日志 `work/wp1-build/build-local-probec-fix.log`）；FD 8,388,608 B、img 282,624 B 尺寸不变；决定性核查：新编译的 PlatformPei.obj 位码中实见 `call void @BuildFvHob`（llvm-dis 输出）。
- 第二轮套件：`work/probeC/uxprobec2-sdcard.zip`（sha256 `3342b211…73`），uxboot.img 新 md5 `b620a1cd…`，verify_package.py 27 项复跑全 PASS（校验项与镜像内容无关的部分不变；镜像头/shim/FD 项对新构建重新成立）。

## 4. 第二轮预期与判读要点

- 预期推进：`SEC: FV decompressed (Success)` → `Loading DxeCore at …`（PrePiLib 的 LoadDxeCoreFromFfsFile 调试图）→ DXE 驱动逐个加载的 DEBUG 输出 → BDS。BDS 无启动设备时应打印并停住（无 UiApp），属预期终点。
- 仍可能的新故障点（按链序）：FV_IMAGE 的 GUID 定义段解压（LZMA 构造函数已跑过，风险低）；DxeCore 找 DXE_CORE 文件（同一 FV HOB 机制，解压后 FwVol.c 会为解压出的 FVMAIN 再发 HOB，链路自洽）；定时器/CNTVOFF 行为（notes/06 §6 遗留观察项，看 DXE 是否有异常停顿）。
