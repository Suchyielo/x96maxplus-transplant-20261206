# notes/67 — b13 判读（v1.9 真机验证）与下一段：cache carrier

日期：2026-12-03。证据：E0104 / F0071。日志原件 probeL1b13.log
41,323 B / 8fdcdca9…（老板直传，哈希合，非截断本）。

## 1. b13 判读

- 写卡按 E0101 只写头前缀；写后 userdata 全量仍 fd43ee70…093
  （本轮写前门已按续140 降级，agent 仍做了全量——照实记，
  下轮书已改抽验）。
- 回归全中；阶段 2 挂载复现（volume device 8846FE78… →
  /dev/disk4s1、disk4s1 mount-complete）。
- **v1.9 真机验证**：688 行 `bulk phase begin`；发布后 cmd/poll
  打印 = 0；bulk 汇总 17 行至 reads=17408 blocks=5739576
  （≈2.94 GB），约 3.7 分钟推到 launchd/dyld——对比 b12 的
  300 秒 265 MiB，吞吐约 11 倍。F0070 的修复成立。
- 新终点（预期分段的下一格）：launchd 装载时 dyld 映射共享
  缓存被内核 shared_region 检查拒绝——
  `map(...'dyld_shared_cache_arm64'): not on process' root volume nor preboot volume`
  → `dyld cache '(null)' not loaded` → libSystem 装载失败 →
  initproc panic。无 ignition 横幅（dyld 还没跑到 libignition）。

## 2. 机制（补丁原文，逐字读）

- 原版检查（vm_unix.c，被 offline-owner-cache-carrier.patch
  引用的上下文）：缓存文件须在 root 卷，或其卷 == 查
  `/private/preboot/Cryptexes` 得到的卷。我方布局里 SystemOS
  卷直接挂在 /private/preboot（不是 Cryptexes 子目录下的
  镜像卷），原版路径必然不合——这正是 carrier 补丁存在的
  理由。
- carrier 的接受条件（native_owner_shared_cache_carrier）：
  进程根 == rootvnode、文件为常规文件；root 卷与缓存卷不同、
  均只读 APFS；两卷设备分别经我方钩子按 UUID
  （04769D26…/8846FE78…）核对一致；查
  `/private/preboot/System/Library/Caches/com.apple.dyld`
  目录在缓存卷上且**缓存文件的父目录正是它**（即 dyld 必须
  走 CACHE_STARTUP 注入的 DYLD_SHARED_CACHE_DIR 路径开缓存）；
  root 设备经钩子授权。接受后同时绕过 scdir_enforce 路径检查。
- 可观测性：accepts/rejects 计数与 root/file 设备号是全局
  变量（无运行打印，判读仍靠推进量 + shared_region 错误行
  消失）；WRONG_UUID 变体（9846FE78…）是诊断错值，不得开，
  且该字面在产物中须为 0，可作负向 host 门。

## 3. 构建侧（基线脚本 r21 镜像 + 上游副本双核）

- 旗标：`CONFIG_XNU_OWNER_CACHE_CARRIER=y` →
  XNU_OWNER_CACHE_CARRIER=1；守护只有一条：要求
  CACHE_STARTUP=1（已开）。无 AUDIT/TRUST 式额外守护。
- 消费者：vm_unix.o 经 CFLAGS_ADD 拿 define，印戳
  `.owner-cache-carrier-mode` 自动失效 vm_unix.o。
- 补丁门：`!CONFIG_CSR` + DEVELOPMENT/DEBUG——我方构建形态
  与 b13 日志（原版检查实际运行）一致，未核项无（构建时以
  strings 门复核：carrier 全局名 ≥1、9846FE78 字面 = 0）。

## 4. 排轮修订（对 notes/65 §5 的更新）

- R24（新）：只开 CACHE_CARRIER → kernel19，b14 一启。
  判据：host 门（上）+ b14 中 shared_region 的
  "not on process' root volume nor preboot volume" 不再出现、
  libSystem 装载、launchd 推进（ignition 横幅或其后停点）。
- 其后顺延：R25 = BOOT_MANIFEST（原 R24），R26 =
  DATA_MOUNT + 种子（原 R25）。notes/65 的 (c) 分轮/合轮
  决定现适用于 R25/R26；R24 单旗标单问题，不并轮。

## 5. 参考资料

- probeL1b13.log 原件（判读行号以 agent 报告与 Muse 复核
  的 744–810 段为准）；probeL1-说明.txt L1-114…L1-120。
- patches/xnu/offline-owner-cache-carrier.patch 全文 108 行。
- build-xnu-4k-baseline.sh（上游副本 528–550 行与本地 r21
  镜像 542–564 行双核一致）。
- notes/63（阶段 2 的 UNION/CRYPTEX 划分）、notes/64
  （v1.9）、notes/65 §2（旗标链总图）。
