# notes/66 notes/65 三项未核的本地核查：--gib 8 内存账、xnu-12377 补丁差、R24 前置 ADT 检查

> 用途：闭合 notes/65 §7/§8 里本地能核清的三项（--gib 取值、xnu-12377
> 补丁副本差异、ADT 不含 boot-manifest 属性），只做 host 只读核查，
> 不改构建、不改任务书、不动任何设备。2026-12-03 中午 Muse 本地核查。
>
> 结论一览：三项全部闭合，见 §2–§4。仍未核：b13 结果、macOS 侧脚本
> 来源、lingling live 基线脚本版本（均需真机/macOS 会话或 lingling，
> 本地核不了）；--skip-setup 与分轮/合轮等老板定（§5）。
>
> 本稿是 host 核查准备，未产生新的真机证据；不新编 E/F 号，
> 核查命令与哈希全文记在正文里，R24 任务书可直接引用本稿 §2–§4。

## 1. 核查方法

- 每项都用两处以上独立来源互证（源码原文 + 行号；文件哈希；
  补丁 diff 全文），不是凭记忆。
- ADT 检查用的是 b13 套件实际进载荷的那份 ADT（sha256 与任务书
  校验脚本里的 pin 逐字一致），不是只查了工作副本。

## 2. --gib 8 的内存账：闭合，8 GiB 逻辑卷只占非零页的内存

依据：`~/workspace/tvbox/src/UniXNU/drivers/RamBlock/NativeRamBlock.cpp`
全文 717 行（本次逐字读了第 27–130、360–430 行关键段）与
`SeedDisk.h` 第 69–72 行；对照 gtaxllte 实测打包体积。

- 源码注释原文（NativeRamBlock.cpp:74）：“A disk above 2 GiB keeps
  only the nonzero pages of its seed (SeedDisk.h), in memory proportional
  to the content”。
- 代码分叉（:379–390）：`logical > 0x80000000`（>2 GiB）时走 big
  路径——先 `seedCountNonzero` 数非零页，再按非零页数分配
  `big.index` / `big.page`（各 `nonzero × 8` 字节），`seedImportSparse`
  只把非零页拷进自有内存；`isBig=true`。≤2 GiB 才走
  `sparse.pages` 全逻辑页指针表。8 GiB 逻辑卷必走 big 路径。
- 常驻内存账（:420）：`native_ram_block_resident_bytes` 在 big 路径
  下等于 `big.resident`，即非零页 × 4096；另加每非零页 16 字节的
  index+page 表。零页不占内存——8 GiB 逻辑长度本身不是内存成本。
- 打包文件本身的上限（:370）：packed 输入的字节数 `bytes` 须
  `≤ 0x80000000`（≤2 GiB），否则直接拒绝。这是 .dbr 文件的上限，
  不是逻辑卷的上限。gtaxllte 的 8 GiB 种子打包后只有 1,040,512 B
  （notes/65 §6.1），我方种子是同一套 iPadOS `/private/var` 模板，
  打包体积同量级，远低于 2 GiB 门。
- 哈希成本（SeedDisk.h:69–72）：>2 GiB 的盘只对“大小 + 非零页及
  其索引”做 SHA256，注释明写“hashing a 200 GiB disk of zeros does
  not take minutes”——8 GiB 零页不会拖慢启动哈希。
- 诚实记一处未设的开关：`boot-payload-release=1`（导完种子后把
  打包文件占的 loader 内存还给 VM，NativeRamBlock.cpp:412–415）
  在我方构建脚本、mount 补丁、board.toml（`src/UniXNU-x96maxplus/board.toml`
  全文 98 行已查）、notes/、PLAN.md、DECISIONS.md 里均未出现，
  即当前配置不释放，打包文件在启动后仍常驻。但它只有约 1 MB 量级，
  不影响 8 GiB 的结论；是否补这个 boot-arg 是 R25 任务书的可选项，
  不必为它改 --gib。
- 结论：**--gib 8 可以定**。4 GB 内存盒子上的真实代价是种子
  实际内容的非零页（模板量级，数十 MB 以内预期），不是 8 GiB。
  唯一待实测的是我方种子造出后的实际非零页数与打包体积
  （macOS 会话产出时记数，不改结论，只作复核）。
- 双源复核（2026-12-03 中午追加）：实际进构建的是我方分叉
  `src/RamBlock-x96maxplus/NativeRamBlock.cpp`，不是上游原文——
  已核对：分叉同样含 :74 注释、:396 `logical>0x80000000` 分叉、
  :403 `isBig=true`；与上游的 diff 共 33 行，全部是 NRB-DIAG
  诊断 IOLog 的增补，无逻辑改动。§2 结论对实际构建物同样成立。
  另：`boot-payload-release` 的读取逻辑分叉 :429 与上游一致；
  别台记录（sheng，macOS 27.3）显示该开关在其 board 上设为 1
  时可归还约 40 MiB——那是别台的 board 配置，不是我方的。

## 3. patches/xnu 与 patches/xnu-12377 的同名补丁差：闭合，无影响

依据：`diff` 全文（2026-12-03 中午实跑）。

- `offline-owner-boot-manifest.patch`：仅 hunk 行号不同
  （`@@ -566` 对 `@@ -572`），补丁体内容逐字相同——同一补丁
  对不同 XNU 基线的行号漂移。
- `offline-owner-systemos-mount.patch`：是另一套 XNU 世代 +
  另一台设备的变体，差异三处：(a) hunk 行号与调用点行号全系
  后移（`kern_exec.c` 约 7013→7940 行一带）；(b) API 随 XNU
  演进（`#include <CodeSignature/Entitlements.h>` → 
  `<CoreEntitlements/CoreEntitlements.h>`，`VM_FLAGS_ANYWHERE` →
  `VM_MAP_KERNEL_FLAGS_ANYWHERE()`）；(c) 设备身份不同——
  xnu-12377 版的 cache UUID 字面是
  `7A23BAC7-E86D-4DF4-B181-E6D80F212AE5`，不是我方的
  `8846FE78-2910-4297-AF97-D59BB6F8FC16`，root UUID 用
  `XNU_OWNER_ROOT_VOLUME_UUID` 宏而非我方字面
  `04769D26-2CA0-4825-B443-E2E5F88300F2`。
- 结论：我方构建走 `patches/xnu/` 一系（notes/63 已定），
  xnu-12377 目录是新 XNU 世代/别台设备的副本，差异是预期的，
  不改动、不混用。R24 前无需重核，除非构建脚本改切补丁目录。

## 4. R24 前置：ADT 不含 boot-manifest 属性：闭合，当前 ADT 通过

依据：b13 校验脚本 `work/probeL1build/verify_package_b13.py`
第 99 行 pin + 本地 sha256 实测 + 原始字节检索。

- b13 载荷 ADT 的 pin（校验脚本原文）：
  `235c993884d9e5de91fc0049d256e67b76e7bcade18678bc34fa17383ba34144`；
  本地 `work/b11/kernel.macho.adt` 实测 sha256 与该 pin 逐字一致，
  即 b13 套件进载荷的 ADT 与 b11 工作副本是同一份文件。
- 原始字节检索（2026-12-03 中午实跑）：`kernel.macho.adt`
  （13,208 B）、`repro.adt`（13,000 B）、b13 套件的
  `uxdtb.img`（94,504 B，U-Boot 用 DTB）三份里，
  `boot-manifest-hash` 与 `owner-boot-manifest-domain` 均 absent。
- 一处易误读已排除：b13 套件 `uxboot.img`（54,908,928 B）里能
  搜到 `boot-manifest-hash` 字面——那是内核二进制里补丁代码
  自带的字符串常量（补丁原文第 43 行
  `chosen->getProperty("boot-manifest-hash")`），不是 ADT 属性；
  publish 成功与否看的是 ADT 里有没有这两个属性，uxboot.img
  的命中不构成前置失败。
- 结论：R24 前置检查对当前 ADT 通过。若 R24 前 ADT 重新生成，
  须对新文件重跑一次字节检索（本稿的命令可直接复用）。

## 5. 仍未核 / 仍等老板定的事

1. b13 结果——阶段 3 全部执行的触发条件，未出（notes/65 §1
   的条件句不变）。
2. `--skip-setup` 开不开：老板定。
3. R24/R25 分轮还是合轮：老板定（本稿 §2 只闭合了 --gib，
   不改变分轮建议的理由）。
4. macOS 侧脚本来源路径（notes/65 §6.3 第 1 条）：需 macOS
   会话前核，本地核不了。
5. lingling live 基线脚本若已超 r21：R24 任务书前置步须重扫
   live 脚本同段（notes/65 §2），本地核不了。
6. 我方种子造出后的实际非零页数与打包体积：macOS 会话产出
   时记数复核（§2 末）。

## 6. 参考资料与覆盖范围

本轮逐字读过 / 实跑过（结论所依）：

- `~/workspace/tvbox/src/UniXNU/drivers/RamBlock/NativeRamBlock.cpp`
  717 行（关键段 §2 所列行号逐字读；其余行未逐字读——与 --gib
  结论无关）；我方分叉 `src/RamBlock-x96maxplus/NativeRamBlock.cpp`
  （:74/:396/:403 核对 + 与上游 diff 全文 33 行，均为 NRB-DIAG）。
- `~/workspace/tvbox/src/UniXNU/drivers/RamBlock/SeedDisk.h`
  第 69–72 行（哈希成本）；`drivers/RamBlock/AGENTS.md`（组件
  守则，已读）；`~/workspace/tvbox/src/UniXNU/AGENTS.md`（“See docs.”）。
- `diff patches/xnu/offline-owner-boot-manifest.patch
  patches/xnu-12377/offline-owner-boot-manifest.patch` 与
  `diff patches/xnu/offline-owner-systemos-mount.patch
  patches/xnu-12377/offline-owner-systemos-mount.patch` 全文。
- `work/probeL1build/verify_package_b13.py` 第 1–100 行
  （ADT pin 在第 99 行）；本地 `sha256sum work/b11/kernel.macho.adt`
  与三份 ADT/DTB 的原始字节检索。
- `src/UniXNU-x96maxplus/board.toml` 全文 98 行
  （boot-payload-release 缺席）；构建脚本与 mount 补丁的
  boot-payload-release 检索（阴性）。
- 本项目：notes/65 全文（本稿闭合的对象）；notes/63、notes/64
  （旗标划分与 b12 判读，背景）。

未读：NativeRamBlock.cpp 其余行（与 --gib 无关）；`patches/xnu-12377/`
其余补丁（与阶段 3 无关）；macOS 侧文件（本地无）。
