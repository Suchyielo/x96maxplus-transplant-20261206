#!/usr/bin/env python3
"""Append L1-227..L1-229 (b39, b40, b41 + the tvOS material) to the L1 ledger."""
import hashlib
from pathlib import Path

PATH = Path('/mnt/d/caogao/wp9/probeL1-说明.txt')
old = PATH.read_bytes()
prefix_sha = hashlib.sha256(old).hexdigest()
prefix_size = len(old)

SECTION = """L1-227  b39 只改 boot-args：panic 不是病根，静止才是
----------------------------------------------------------------

**改动**：内核一字不改（仍是 b38 的 `19b611da…`），只在命令行加
`panic_on_crash_disabled=1`（`bsd/kern/kern_exit.c:1695` 的 TUNABLE；设为真后
`proc_should_trigger_panic()` 对非 launchd 进程一律返回假）。

**结果**：

- 全程没有一次 `panic(`——b38 那条 `watchdogd[98] exited` 消失；
- 但也没有前进：块读计数停在 `reads=9216`（b38 同一阶段已到 70656），
  日志停在 `shared_region ... vm_shared_region_start_address() failed` 之后；
- 结论：b38 的 panic 只是"崩溃后的清场"，**真正的病根在更下面**。

**同时把 b38 日志尾部读完了**（上一轮只看了前 28 KB），才看到决定性证据：

    apfs_announce_hash_mismatch:146: disk4s1 Data hash mismatch for 16384 bytes
    at offset 5046272 in data stream 89 of inode 89:
    expected 832721f8...e05c3, got 52ede04a...
    Process[40] crashed: powerd. Too many corpses being created.

即**读盘读出来的数据本身是坏的**，而且是 16 KiB 一段、间歇出现。

----------------------------------------------------------------

L1-228  b40 给 DMA 缓冲区补 cache 维护：早期引导通关，但损坏只减不消
----------------------------------------------------------------

**诊断**：驱动对 bounce buffer 只调 `flush_dcache64(gDmaPhys, bytes, 1)`
（物理地址 + clean 语义，且这套 primitive 是按 Apple 的"DMA 一致"假设编的）。
Amlogic 的 SD/eMMC 控制器不 snoop CPU cache，于是旧缓存行会继续供给数据。

**改动**（`MesonMmc-x96maxplus/MesonMmc.cpp`）：新增 `dcacheInvalRange()`，
按**内核虚拟地址**逐 64 字节 `dc ivac`（clean+invalidate）+ `dsb sy` + `isb`，
替换 `cacheCleanBeforeDma`/`cacheInvalidateAfterDma` 的函数体。
（注意：真正被编译的是 `tree/drivers/MesonMmc/MesonMmc.cpp`，它与
`/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp` 同一个 inode；一开始改的
`stage-r11d/` 是旧拷贝，已还原。）

**结果（内核 `1e269101…`）**：

    c[6]p[2]m[3]e[255] AMFI 放行 init_exclavekit
    Sending validated cache to launchd
    Cache sent to launchd successfully
    com.apple.xpc.launchd (boot): Early boot complete. Continuing system boot.

**首次出现 `Early boot complete`**，`MobileGestaltHelper` / `bluetoothd` /
`powerd` / `watchdogd` / **SpringBoard** 都被拉了起来，前期 `hash mismatch` 归零。
但进程一多，损坏又回来（22 次，且 `obj_checksum_verify` 报 disk5 容器坏），
SpringBoard 连续崩（`Too many corpses being created`）。

----------------------------------------------------------------

L1-229  b41 把 bounce buffer 的拷贝放进锁内：损坏归零，用户态站住
----------------------------------------------------------------

**根因（第二个）**：`MesonMmcBlock::read()` 在失效之后立刻
`IOLockUnlock(gControllerLock)`，**真正的 `writeBytes` 拷贝在解锁之后**：

    cacheInvalidateAfterDma(n * kBlockSize);
    ... CMD12 ...
    IOLockUnlock(gControllerLock);            <- 窗口打开
    ...
    buffer->writeBytes(done * kBlockSize, gDmaVirt, chunkBytes);   <- 仍在读共享缓冲

`gDmaVirt` 是全窗口共用的 256 KiB 缓冲，别的窗口在这段空档发起 DMA 就会覆盖它，
形态正好是"16 KiB 一段、并发越多越坏"。

**改动**（`b41-patch-mmc.py`）：把 `writeBytes` 移到锁内（失效之后、解锁之前），
失败路径用 `copiedBytes`/`chunkBytes` 比较保留原语义。

**结果（内核 `10c21d7a…`）**：

| 指标 | b40 | b41 |
|---|---|---|
| `hash mismatch` | 22 | **0** |
| `obj_checksum_verify` / `Container corruption` | 多 | **0** |
| `Process[N] crashed:` | 连续 | **0** |
| 块读 | ~70k 后崩 | **108,544 持续** |

日志走到 `KextLog: Loading FileSet KC(s)` → `driverkitd is active` →
`MobileGestaltHelper[96] ... unnest ... of DYLD shared region` 之后**静止**
（块读冻结、无崩溃），下一个待查点是熵源：

    failed to load kernel prng seed: (-76) (2) No such file or directory
    failed to load virtual random: (-147) (-536870212)

而 `UniXNU/components.toml` 里没有任何 random/entropy 组件。

**同一轮完成的 tvOS 物料（轨道 B）**：

- 用户的 OTA（`689e4f129d…zip`，3.5 GB）经 `AssetData/Info.plist` 确认为
  **AppleTV6,2 / 17.6.1 / 21M80 / J105aAP / EAPFS / ContainsSFRContent**；
- `kernelcache.release.j105a` 是 DER 包裹的 IM4P（`30 83 f3 f9 … "IM4P" … "krnl"`），
  LZFSE 流从偏移 61 开始；用 `/opt/unixnu-linux/bin/lzfse -decode` 解出
  fat Mach-O 44,777,500 B，取 arm64 slice **44,777,472 B**
  sha256 `8a1d44b8a12d246dfd0cc377a7016d4bb113b11a90294f8c3607e6573a30f1be`；
- `__PRELINK_INFO/__info` 里是 `<dict>` 无 prolog、kext 数组键为
  `_PrelinkInfoDictionary`，共 **177 个 kext**；
- 与我们 32 个 root 做差集：**一个不缺**（tvOS 多的 145 个是 AGX 固件、
  AppleAVE2、Bluetooth、BCM WLAN、D5500/ANX DPTX、ATV6PMPFirmware 等）；
- 用 `emit_prelink.py` 拿我们的内核 + tvOS 的 kernelcache + 原 32 root 跑：
  **rc=0，产物 50,622,464 B**（"executable bytes unchanged"）。
  ABI 兼容性这个最大未知已排除。

**tvOS 上机还差**：AMFI 早安全初始化地址（现用的 `0xfffffff005ab4ae0` 是 iPadOS
内核里的）、ADT 身份改成 AppleTV6,2、以及 tvOS 根卷（OTA 的 payloadv2 是更新流，
Restore IPSW 更稳）。

----------------------------------------------------------------

"""

block = SECTION.encode('gbk')
with open(PATH, 'ab') as handle:
    handle.write(block)
new = PATH.read_bytes()
print('prefix  %d B sha256 %s' % (prefix_size, prefix_sha))
print('appended %d B' % len(block))
print('now     %d B sha256 %s' % (len(new), hashlib.sha256(new).hexdigest()))
print('prefix unchanged:', hashlib.sha256(new[:prefix_size]).hexdigest() == prefix_sha)
