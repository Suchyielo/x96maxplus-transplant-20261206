# notes/72 — R26 预检脚本先验：缺 `user_addr_t` 型别已修，9 场景本地通过

日期：2026-12-03。本地只读核查 + /tmp 重建验证，无构建、
无上机、无 lingling 操作。结论先行：**R26 任务书计划的宿主
预检脚本 `scripts/check-native-data-mount-path.py` 原样跑不
起来**——前置声明（prelude）缺 `user_addr_t` 型别，clang
18.1.8 单根报错、编译即停。已修一行，两份副本同步，本地
clang 18.1.8 重跑 9 场景全过。R26 上机前只需把修好的脚本同
步到 lingling（任务书加一步），不再有别的缺口。

## 1. 触发：为什么现在查它

- notes/71 §1 把该脚本列为 R26 任务书的构建前置门（tree 步
  之后、build 步之前跑，9 场景故障注入，全过才构建），并称
  本地副本没有构建树的 `.cache/xnu-work`，所以本地跑不了。
- 本轮复核了该说法：`src/UniXNU/.cache` 不存在；
  `work/wp9-build/UniXNU/out/.../tree/.cache` 只有 `firmware`，
  无 `xnu-work`；本地原始 xnu 在
  `out/feeds/xnu-b7545ced/bsd/kern/kern_exec.c`，其中
  `native_owner` 出现 0 次（未打补丁）。notes/71 的判断成立。
- 但脚本只读一个文件（`.cache/xnu-work/bsd/kern/kern_exec.c`），
  而补丁本身在本地：`patches/xnu/offline-owner-systemos-mount.patch`
 （321 行，src 与 wp9-build 两副本比对一致）。于是可在 /tmp
  重建打补丁后的 kern_exec.c，再跑脚本逻辑——测的是补丁文本
  自身，不是 lingling 的 tree 应用结果；后者仍由 R26 在
  lingling 上跑脚本验收。

## 2. 重建（/tmp，全程不碰原件）

- 底本：`work/wp9-build/UniXNU/out/feeds/xnu-b7545ced/bsd/kern/kern_exec.c`
  （原始 xnu）。
- `patch -p1` 干跑通过，实打退出 0、无 fuzz/offset 提示、无
  .rej；打后文件 sha256
  `4192df37b9981a009e72c6231ff0017802260c5a52217f904b9d81e137c794ea`，
  `native_owner` 出现 61 处，`native_owner_data_prepare` 在
  7200 行。
- 独立复核（`verify_reconstruction.py`，机械对照，非自证）：
  按脚本切片逻辑（自 `static int\nnative_owner_data_prepare(`
  起，至 `\ndone:` 后的首个 `\n#endif` 止）抽出的函数 2,917 B、
  sha256 `b39109aa8196022a0d4d73c1b96314335594cd95be8114115302c1ff540060d9`，
  63 行逐行均为补丁 hunk 行（`+`/上下文行去前缀后）的子序列，
  缺失 0 行。**重建的函数与补丁规定逐字一致，未引入代码。**

## 3. 缺陷：原脚本编译即停（双编译器复现）

- 原脚本（未改）+ 本地 clang 18.1.8（`work/local-toolchain/llvm18/bin/clang`，
  配 `compat-lib/libtinfo.so.5`，即项目工具链）：
  `test.c:44:37: error: unknown type name 'user_addr_t'; did you mean 'user64_addr_t'?`
  唯一报错，退出 1。gcc 13.3 同样在同行报错（另带若干
  未使用 mock 的级联警告，根因同一处）。
- 根因：补丁第 201 行函数签名是
  `native_owner_data_prepare(proc_t p, user_addr_t scratch)`；
  脚本 prelude 第 24 行只定义了 `user64_addr_t`，全文无
  `user_addr_t`。正典定义：xnu `bsd/arm/types.h:77`
  （arm64）：`typedef u_int64_t user_addr_t;`。
- 影响：该脚本此前从未在任何地方跑通过（R26 首用），若不修，
  R26 在 lingling 上 tree 步之后、build 步之前会直接卡在预检
  编译，白白消耗一轮 agent 时间——与第三钩子同类问题（工具
  与产物脱节），本地可查清。

## 4. 修复（一行）与验证

修复（prelude 第 24 行后加一行）：
```
typedef user64_addr_t user_addr_t; /* xnu bsd/arm/types.h: u_int64_t user_addr_t (arm64) */
```
- 已同步写进两份副本（此前 diff 一致，修后 diff 仍一致）：
  `~/workspace/tvbox/src/UniXNU/scripts/check-native-data-mount-path.py`
  与 `~/workspace/X96max+-transplant-appletv/work/wp9-build/UniXNU/scripts/check-native-data-mount-path.py`，
  修后 sha256 均为 `09fa3cb8594969bd7f238f517fb5a3ab2a1bf82af15179c558d38deca4cba594`。
- 修后脚本原文（从仓库副本重拷进 /tmp，与仓库逐字节一致）
  + clang 18.1.8 + ASan/UBSan 重跑：退出 0，
  `PASS: actual native mount path without md0; 8 provider/range/mount/copyout/device/readonly/filesystem refusal paths`，
  report.json：`function_sha256 b39109aa…060d9`（与 §2 独立抽取一致）、
  `passed true, cases 9, apis_mocked true, actual_apfs false, hardware_observed false`。
- 同类扫查：`scripts/*.py` 中仅此脚本用 `user64_addr_t`；
  其余 `check-native-*.py` 为 checkpoint 类脚本，不抽此函数，
  不受影响。

## 5. 边界与遗留（明写，未核的写未核）

- 本轮验的是**补丁文本**的函数；lingling 的 tree 步是否把补丁
  同样干净地打进 `.cache/xnu-work`，仍由 R26 在 lingling 上跑
  修后脚本验收（该脚本自带 function_sha256，可与本轮
  `b39109aa…060d9` 对照——对不上即 tree 应用有差异）。
- R26 任务书必须加一步：**先同步修后脚本到 lingling，再跑预检**
  （此前轮次的同步惯例：产物/脚本由 Muse 侧推，lingling 侧验哈希）。
  lingling 上是否已有旧版脚本副本——**未核**（未动 lingling，
  按规矩须先告知老板再操作）；任务书的同步步应覆盖它。
- 9 场景皆 mock API，不执行 APFS、不涉硬件；DATA_MOUNT 真机
  行为仍由 b16 验收。notes/71 的 b16 预判表（6 项）不受影响。

## 6. 参考资料

- `scripts/check-native-data-mount-path.py` 全文（70 行，修前/修后）；
  `patches/xnu/offline-owner-systemos-mount.patch`（签名 201 行，
  调用点 285/289 行）；`out/feeds/xnu-b7545ced/bsd/kern/kern_exec.c`
  （底本）；`bsd/arm/types.h:77`（`user_addr_t` 正典定义）；
  notes/71 §1（脚本列入 R26 前置的依据）；`/tmp/r26-precheck/`
  重建目录（重建文件、verify_reconstruction.py、两次运行输出）。
- 证据登记：待主流程编号（本轮未新编 E/F 号）。
