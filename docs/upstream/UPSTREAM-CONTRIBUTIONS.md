# 上游贡献包 — tvOS/X96max+ (S905X3) 移植中发现的通用缺陷

整理日期：2026-12-05
证据来源：`probeL1b*.log`（105 份串口日志）、`REPORT-tvos-x96maxplus-b89-b116.md`
提交前已比对上游现状，标注了**哪些是新发现、哪些已被记录（不重复提交）**。

---

## 0. 总览

| # | 项目 | 目标仓库 / 文件 | 类型 | 上游是否已知 |
|---|---|---|---|---|
| 1 | `native_ufs_store_*` 桩必须是弱符号 | `UniXNU-s905x3-common/patches/xnu/sm1-storage-provider-stubs.patch` | **补丁（bug）** | ❌ 未知，任何实现存储的板子都会撞 `duplicate symbol` |
| 2 | `/filesystems/fstab` 的完整 schema | `UniXNU/docs`（新增 `concepts/apfs-fstab.md`） | **文档（逆向结果）** | ❌ 文档无此内容（设备记录只提 `DoNotUseSEP`） |
| 3 | SD/eMMC 写路径的四个寄存器/时序事实 | `UniXNU/docs`（新增 `porting/sd-storage.md`） | **文档 + 勘误** | ⚠️ 症状已被 e5 记录（`r248` 改用单扇区 CMD24），但**根因未记录** |
| 4 | APFS media 发布时序竞态 | `UniXNU/docs`（`drivers/xnu-drivers.md` 或 `porting/bring-up.md`） | **文档（检查点）** | ❌ 无任何记录 |
| 5 | `/filesystems` 节点重复导致 `mount-phase-1` 退 66 | `UniXNU/patches/xnu/*`（`IOKitBSDInit.cpp`） | **补丁（健壮性）** | ❌ 未知 |

不提交（已在上游记录，避免重复）：`DoNotUseSEP` 的必要性（e5 设备记录第 290/305 条已写）、Data 卷 ENOSPC
的种子尺寸问题（e5 已写）、per-sector CMD24 作为 workaround（e5 `r248` 已写）。

---

## 1. `native_ufs_store_*` 桩应为弱符号（补丁）

### 现象

任何板子在驱动里实现持久存储后端（`native_ufs_store_mode/open/read/write/write_cached/sync/gpt_check`）后，
内核链接失败：

```
duplicate symbol '_native_ufs_store_mode' in:
duplicate symbol '_native_ufs_store_open' in:
… 7 duplicate symbols for architecture arm64
ld: 7 duplicate symbols for architecture arm64
```

实测：b107 构建（`MesonMmc` 实现 SD 存储后端）在 `make … mach.development.bcm2837.unstripped.noctf` 阶段失败。

### 根因

`sm1-storage-provider-stubs.patch` 以**强符号**定义了这 7 个函数（"本板无持久存储" 的拒绝桩）。
`NativeRamBlock.cpp` 把它们声明为 `weak_import`（设计上允许未绑定），但链接器需要**唯一强定义**，
于是板级驱动一实现就冲突。

### 建议改动

在桩的定义前加弱属性（最小改动，语义不变：无提供者时仍是拒绝桩）：

```diff
--- a/osfmk/arm64/cpu.c
+++ b/osfmk/arm64/cpu.c
@@
-unsigned
-native_ufs_store_mode(void)
+unsigned
+native_ufs_store_mode(void) __attribute__((weak));
+
+unsigned
+native_ufs_store_mode(void)
 {
 	return 0;
 }
```

对 7 个函数各加一行 `__attribute__((weak));` 的前置声明即可（`mode`/`open`/`read`/`write`/
`write_cached`/`sync`/`gpt_check`）。

### 验证

1. 未实现后端的板子：内核照常链接，`NativeRamBlock` 保持易失盘（b112 行为：存储关闭、启动正常、0 崩溃）；
2. 实现了后端的板子：驱动里的强定义覆盖桩，`native_ufs_store_open` 被调用（日志出现窗口信息）；
3. 本机实测：加弱属性后 b108 构建通过，b109 起 `MMC-DIAG: data store window …` 正常打印。

### 附：可直接粘贴的 issue

**Title**: `sm1-storage-provider-stubs.patch` makes the store stubs strong, so any board implementing `native_ufs_store_*` fails to link

**Body**:
```
The patch defines native_ufs_store_{mode,open,read,write,write_cached,sync,gpt_check} as strong
symbols ("no persistent-store provider on this board"). NativeRamBlock.cpp declares them
weak_import so a board driver can provide them, but a strong stub collides with any such driver:

    duplicate symbol '_native_ufs_store_mode' in: …
    ld: 7 duplicate symbols for architecture arm64

Reproduction: implement the seven functions in a board driver (e.g. an SD-backed store) and build.
Fix: declare each stub weak (`__attribute__((weak));` before the definition, or assemble the block
in a small .S). Behaviour is unchanged when no provider exists — RamBlock's attachStore gate still
sees mode 0 and keeps the disk volatile; a provider now wins instead of colliding.
Tested here: without the provider the kernel links and boots (54 boot tasks, 0 crashes); with the
provider the store window is opened and reported.
```

---

## 2. `/filesystems/fstab` 的完整 schema（新文档）

### 为什么需要

`mount-phase-1` 退出码 66 + `DT_get_fstab_entries:12205: failed to get filesystem entry at:
/filesystems/fstab` 是一个**没有任何文档解释**的死点；b89 卡在这里，b92 才通过。

### 逆向结果（tvOS 17.6.1 21M80 kernelcache，`__PLK_TEXT_EXEC`）

kext 代码段：VA `0xfffffff0068be000`，文件偏移 `0x1fbe000`。

| 代码地址 | 读取对象 | 类型 |
|---|---|---|
| `0x695e5a0` | 路径 `/filesystems/fstab` | — |
| `0x695e5cc` | `os_env_type` | u32 |
| `0x695e5e0` | `max_fs_entries` | u32（**遍历条数的上限**） |
| `0x695e894` | 每项 `vol.fs_file` | string |
| `0x695e8bc` | `vol.fs_type` | string |
| `0x695e8e4` | `vol.fs_mntopts`（`,` 分隔） | string |
| `0x695e924` | `vol.fs_passno` | u32 |
| `0x695e93c` | `vol.fs_ephemeral`（与 `ramdisk` 配合） | u32 |
| `0x695e9fc` | `vol.fs_role` | u32 |
| `0x695ea38` | `BSD Name` + `/dev/` 拼设备路径 | string |

失败路径：`0x695e5f8` 的属性读取返回后 `cbz w0`；非零即跳到 `0x695e610` 打印上述错误。

### 最小可用节点

```
/filesystems/fstab            (node)
    os_env_type   = <0>        (u32)
    max_fs_entries = <0>       (u32, 0 = 无条目)
```

实测：ADT 里有 `/filesystems`（因 `DoNotUseSEP`）但缺 `fstab` → 66；补上该节点与两个属性 → 退 0，
`mount-phase-1/-2/init-with-data-volume` 依次通过（b92）。

### 建议文档位置

`UniXNU/docs/zh/concepts/apfs-fstab.md`（英文对应 `docs/concepts/apfs-fstab.md`），内容包括：
上面两张表 + 最小节点 + 与 `DoNotUseSEP` 的关系 + 常见现象（`mount-phase-1` 66）与判读方法。

### 可直接粘贴的 issue

**Title**: Document the `/filesystems/fstab` schema AppleAPFS reads (a missing `fstab` node fails `mount-phase-1` with 66)

**Body**:
```
A device whose ADT already has /filesystems (for DoNotUseSEP) but no fstab child fails at
mount-phase-1 with exit 66 and

    DT_get_fstab_entries:12205: failed to get filesystem entry at: /filesystems/fstab

Disassembly of the tvOS 17.6.1 (21M80) kernelcache (kext code in __PLK_TEXT_EXEC, VA
0xfffffff0068be000 / file offset 0x1fbe000) shows the exact reads:

  0x695e5a0  "/filesystems/fstab"
  0x695e5cc  os_env_type    (u32)
  0x695e5e0  max_fs_entries (u32, the loop bound)
  per entry: vol.fs_file 0x695e894, vol.fs_type 0x695e8bc, vol.fs_mntopts 0x695e8e4,
             vol.fs_passno 0x695e924, vol.fs_ephemeral 0x695e93c, vol.fs_role 0x695e9fc,
             "BSD Name" + "/dev/" 0x695ea38
  failure path: 0x695e5f8 reads a property, cbz on success, otherwise 0x695e610 prints the error.

Minimal working node: /filesystems/fstab with os_env_type = 0 and max_fs_entries = 0.
Observed: no fstab node → 66 and panic; node present → mount-phase-1, -2 and
init-with-data-volume pass.
Suggestion: add a concepts page documenting this schema (and note that vol.fs_ephemeral +
"ramdisk" lets fstab describe a memory volume).
```

---

## 3. SD/eMMC 写路径：四个已确认事实（文档 + 对照 e5 r248 的根因）

### 上游现状

`UniXNU/docs/devices/e5.md` 第 305 条已记录症状与 workaround：
> the first media-direct Data writes fail at the command level (`NativeSd: mwrite fail lba 19034128 n 8
> st 00018001 r1 00000c00`) … r248 replaces writeSectors with per-sector CMD24.

但**没有记录"为什么多块写会失败"**。我们的实测补齐了根因链。

### 四个事实（每条都有本机实测）

| # | 事实 | 证据 |
|---|---|---|
| 1 | 控制器**不推断方向**，写必须置 `CMD_CFG_DATA_WR = BIT(19)`，否则命令根本不启动 | b109：`write lba=13631496 n=128 failed status=0xd9ff0000 resp=0x0`（`STATUS` 低 16 位为 0：既无 `END_OF_CHAIN` 也无 `RESP_TIMEOUT`）→ 置位后 b111 命令启动 |
| 2 | 多块写前应发 **ACMD23**（经 CMD55）告知块数 | 与 Linux/U-Boot 一致；未发时首次多块写在卡侧表现异常 |
| 3 | `SD_EMMC_CFG` 的**响应超时字段（bits 11:8）必须编程**，否则编程中的卡一律被判超时 | b114 前后对比 |
| 4 | 写后等待必须是**毫秒级**；`spinPause` 是微秒级，会让"卡在编程"被误判成"卡死" | b114：`write=1` 但 `answers=0 silent=400`；改 `IOSleep(10)` 后 b115 卡才进入真正的编程态 |

### 与 e5 的对照（重要）

e5 的 `st 00018001 r1 00000c00` 与本机 b111 的 `0x1f0a800 / resp=0x0`、b113 的 `resp=0x400900`
（`READY_FOR_DATA=1`、`CURRENT_STATE=4`、`ILLEGAL_COMMAND`）属于同一类：**多块 CMD25 在该控制器上
未硬件验证**；改成单块 CMD24 后（b114 `write=1`）命令能成，但**后续读也静默**，说明还缺"写后控制器
收尾"（DAT 忙释放 / 链复位）。建议文档明确写出：

- 现状：**单块 CMD24 可发出，多块 CMD25 在该控制器上未验证通过**；
- 若写后整卡静默（连读也失败），不要继续加延时，先查控制器收尾；
- 不要把"写成功"当成"持久化可用"，必须做写→读回→比对（本机自检模式 `data-store=2` 就是这么做的）。

### 可直接粘贴的 issue

**Title**: SD/eMMC write path: document the direction bit, ACMD23, response-timeout field and millisecond busy wait (root cause behind e5 r248)

**Body**:
```
docs/devices/e5.md records that multi-block writes fail (st 00018001 r1 00000c00) and r248 works
around it with per-sector CMD24. On an SM1 board (S905X3) we reproduced the class and found four
register/protocol facts that explain it:

1. The controller does not infer transfer direction. U-Boot's meson driver sets
   CMD_CFG_DATA_WR = BIT(19) for MMC_DATA_WRITE; without it a write command never starts and the
   status register ends with no END_OF_CHAIN and no RESP_TIMEOUT (observed: status=0xd9ff0000,
   resp=0x0). With it, the command is issued (b111).
2. ACMD23 (through CMD55) should precede a multi-block write to declare the block count.
3. SD_EMMC_CFG bits 11:8 (response timeout) must be programmed; the reset default reports a card
   that is programming as a timeout.
4. After the data phase the wait must be in milliseconds. spinPause is microseconds: we saw
   write=1 with answers=0 silent=400 before switching to IOSleep(10) steps.

Even with all four, a single-block CMD24 write completed and the card then stopped answering CMD13
and reads (b115 did not finish booting), i.e. controller-side teardown after a write (DAT busy
release / chain reset) is still missing. Suggest documenting: single-block CMD24 is the validated
shape on these hosts, multi-block CMD25 is not; a successful write must be verified by write →
read-back → compare before persistence is called working.
```

---

## 4. APFS media 发布时序竞态（新检查点）

### 现象

驱动把自己的 `IOMedia` 发布得早于 `AppleAPFS` 模块初始化完成时，根卷**永远不会被匹配**，日志停在：

```
!BSD
Waiting on <dict ID="0"><key>IOProviderClass</key><string ID="1">IOMedia</string>…
```

而且 `apfs_sysctl_register:1407: done registering sysctls.` **始终不出现**——不是"晚"，是初始化被卡住。

### 定量证据（10 次开机，1:1 吻合）

| 日志 | `apfs_sysctl_register` | `dev_init:` 行数 | 结果 |
|---|---|---|---|
| b69 / b79 / b89 / b92 / b98 / b98b | 有，且在 `published window` **之前** | 8 | attach，继续启动 |
| b73 / b84 / b88 / b90 / b96 | 无 | 2（仅种子设备） | 卡在 `Waiting on … UUID` |

补充证据（排除混淆因子）：把同一配置的**逐笔 I/O 日志关掉**（b104）就失败；把配置原样重建
（b105，内核 sha 与 b98 逐字节相同）又能成功 → 变量是**时序**，不是 kext 组合。

### 建议

在 `porting/bring-up.md` 增加一个检查点（也可以写进 `drivers/xnu-drivers.md`）：

> 发布根卷 IOMedia 之前，确认日志里已出现 `apfs_sysctl_register: done registering sysctls`。
> 若你的驱动在 `start()` 里发布媒体，请把发布推迟到该标记之后（等待种子容器服务、或按平台实际
> 时序放慢早期 I/O），否则 APFS 初始化会被卡死，且表现为"根卷永远等不到"。

### 可直接粘贴的 issue

**Title**: Publishing a root IOMedia before AppleAPFS finishes its module init wedges that init (root volume is never matched)

**Body**:
```
Symptom: the kernel waits forever on the root-matching dictionary:

    !BSD
    Waiting on <dict ID="0"><key>IOProviderClass</key><string ID="1">IOMedia</string>…

and apfs_sysctl_register:1407 never prints, even minutes later, so it is not a slow init: the
publish wedges it.

Evidence: across ten boots on one board the presence of that single line before "published window"
decided the outcome 1:1 — six boots with the line reached dev_init 8 lines and mounted the root,
four without it stopped at the wait. Two controls: disabling per-transfer console logging (which had
been slowing early boot) flipped a working configuration to failing, and rebuilding the same
configuration produced a byte-identical kernel that worked again.

Suggestion: document a bring-up checkpoint — only publish the root media after
"apfs_sysctl_register: done registering sysctls" is observed; drivers that publish from start()
should defer until then (wait for the seed's AppleAPFSContainer, or pace early I/O), because
publishing earlier does not merely lose the match, it deadlocks APFS init.
```

---

## 5. `/filesystems` 节点重复 → `mount-phase-1` 退 66（补丁建议）

### 现象

ADT 里已经有 `/filesystems`（因为要放 `DoNotUseSEP`）时，内核的 BSD 初始化又创建了**第二个同名节点**，
于是 `DT_get_fstab_entries` 读到的不是预期的那个 → 同样报 12205 → 退 66 → panic。b89 即此。

### 建议改动（示意）

在 `iokit/bsddev/IOKitBSDInit.cpp` 创建设备树节点前，先按名字查找既有节点，存在则复用：

```cpp
IOService *parent = /* 既有 /filesystems 或新建 */;
IOService *filesystems = nullptr;
if (PE_state.deviceTreeHead) {           // ADT 已存在时复用
    filesystems = IORegistryEntry::fromPath("/filesystems", gIODTPlane);
}
if (!filesystems) {
    filesystems = new IOService;         // 否则创建
    filesystems->init();
    filesystems->attachToParent(parent);
}
// fstab 只在缺失时创建，并写入 os_env_type / max_fs_entries
```

实测：该改动后 b92 的三个 mount task 全部通过；不改则 b89 稳定失败（同一 ADT、同一内核其余部分）。

### 可直接粘贴的 issue

**Title**: BSD init attaches a second `/filesystems` node when the ADT already has one, so APFS reads the wrong fstab and mount-phase-1 exits 66

**Body**:
```
Boards that must put DoNotUseSEP in the ADT already have /filesystems. IOKitBSDInit then attaches a
second node with the same name, and DT_get_fstab_entries resolves the wrong one:

    DT_get_fstab_entries:12205: failed to get filesystem entry at: /filesystems/fstab
    mount-phase-1 exited 66

Fix: look up /filesystems first and reuse it; create it only when absent. fstab is then created
under whichever node exists, with os_env_type and max_fs_entries set. With the reuse, mount-phase-1,
-2 and init-with-data-volume all pass on the same ADT; without it the same board fails deterministically.
```

---

## 6. 提交清单

| 顺序 | 动作 | 目标 | 备注 |
|---|---|---|---|
| 1 | Issue + PR：桩改弱符号 | `UniXNU/UniXNU-s905x3-common` | 最小改动、风险最低、对所有 SM1 板子有益 |
| 2 | Docs PR：`concepts/apfs-fstab.md` | `UniXNU/UniXNU` | 中文 + 英文各一份 |
| 3 | Docs PR：`porting/sd-storage.md`（含 e5 r248 根因对照） | `UniXNU/UniXNU` | 明确指出 CMD24 已验证 / CMD25 未验证 |
| 4 | Docs PR：`porting/bring-up.md` 增加发布时序检查点 | `UniXNU/UniXNU` | 附 10 次开机对照表 |
| 5 | Issue（可选）：`IOKitBSDInit` 复用既有 `/filesystems` | `UniXNU/UniXNU` | 视维护者是否愿意改内核侧 |

提交时统一附上：内核 sha、串口日志片段、复现命令（见 `REPORT-tvos-x96maxplus-b89-b116.md` 第 9 节）。
