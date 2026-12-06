#!/usr/bin/env python3
"""Append L1-225 (b37) and L1-226 (b38) to the L1 ledger."""
import hashlib
from pathlib import Path

PATH = Path('/mnt/d/caogao/wp9/probeL1-说明.txt')
old = PATH.read_bytes()
prefix_sha = hashlib.sha256(old).hexdigest()
prefix_size = len(old)

SECTION = """L1-225  b37 给 b33 的三段顺序补日志：窗口健康，问题在“登记”
----------------------------------------------------------------

**改动**：恢复 b33 的顺序，并给每一段加一行日志（第 3 节要求的定位动作）。

**串口（内核 `kernel37-prelinked.macho`，前 16 `ceb7f0e1416dbbce`）**：

    PMGR-BRIDGE: ApplePMGR load 0x00000000
    PMGR-BRIDGE: preModLoad(__kernel__)
    PMGR-BRIDGE: preModLoad -> 0xfffffff498d01720
    PMGR-BRIDGE: static init done, className 'ShengPlatformPower' classSize 0x4b8a8
    panic: Kernel data abort. at pc 0xfffffff0078945dc, lr 0xfffffff007894408

**三条结论**：

1. `g_kernel_kmod_info.name` 是 `__kernel__`，`preModLoad` 返回的是**正常**窗口指针，
   所以“标识符有问题”这条不成立；
2. 元类构造函数在窗口内跑得**完全正常**：`className` 正确、`classSize` 就是 0x4b8a8。
   也就是说 L1-224 说的“窗口只影响登记、不影响能否构造”得到了正面验证；
3. 崩溃点和 b33 **逐字节相同**（postModLoad+0x448，同一分支），所以不是时序问题，
   而是 postModLoad 判定“这个类名已在字典里”后拼 panic 消息时踩到 NULL kext。

下一步不能再在窗口里打转，必须先把“类名字符串、字典里有没有它”变成日志。

----------------------------------------------------------------

L1-226  b38 通关 AMFI：自己的元类早就在字典里，绕过登记窗口即可
----------------------------------------------------------------

**关键发现（b38 第一条新日志）**：

    PMGR-BRIDGE: sStalled 0
    PMGR-BRIDGE: pre-existing class 0xfffffff007ae7f18

`0xfffffff007ae7f18` 就是 `__ZN18ShengPlatformPower10gMetaClassE`（同一个内核的
nm 表逐字节对上）。也就是说：**这个类在开机早期就已经被构造并登记进
`sAllClassesDict` 了**（预链接把归档的静态初始化器列进了开机初始化链，随后内核
自己那次模块装载把它当内核类登记）。这一条把三轮的怪象一次解释干净：

- b33/b37 的 postModLoad 必然看到“重复类”——字典里已经有同名元类；
- b34 的 `getClassName()` 必崩——我们**又跑了一次构造函数**，把已经换成 OSSymbol
  的 className 重新写回了 C 字符串指针，于是 `className->getCStringNoCopy()` 把
  字符串前 8 字节当虚表指针解引用；
- b36 崩在基类 +0x30 是独立的调用约定问题（L1-224），与上面两条无关。

**b38 的做法（不再开窗）**：

1. 只读一次 `sStalled`（`__ZL8sStalled` = `0xfffffff007b1d110`，StalledData 的
   count 在 +0x10）确认窗口是关的——开窗只会把锁留在持有状态；
2. 直接调用翻译单元初始化器构造元类（它自己把 `this` 放进 x0），日志确认
   `className` 指针与 `classSize 0x4b8a8`；
3. 自己做 postModLoad 唯一有用的一件事：把 className 换成真 OSSymbol，写偏移
   `0x18`（依据 `OSMetaClass::OSMetaClass+0x48` 的 `str x20,[x19,#0x18]`），写完用
   `getClassNameSymbol()` 回读确认落地，再调 `getClassName()` 打印；
4. 继续原版工厂造 nub、绑定、attach、registerService。

**串口结果（内核 `kernel38-prelinked.macho`，前 16 `19b611daa96be344`）**：

    PMGR-BRIDGE: sStalled 0
    PMGR-BRIDGE: pre-existing class 0xfffffff007ae7f18
    PMGR-BRIDGE: static init done, className 0xfffffff00713dad8 classSize 0x4b8a8
    PMGR-BRIDGE: className now 'ShengPlatformPower' (0xfffffff4980554a0)
    PMGR-BRIDGE: constructing provider
    PMGR-BRIDGE: provider 0xfffffffbf5c3c000 description 0xfffffff2cb395970
    PMGR-BRIDGE: original AON read 0xffffffff write 0xffffffff read 0xffffffff
    PMGR-BRIDGE: published, matching lookup 0xfffffff497fef800 (nub 0xfffffff497fef800, same)
    ...
    AMFI: PMGRAON latched to: ffffffff
    AMFI: Enabling developer mode since protected data is not available

**AMFI 的墙到此为止**：`AMFI: No PMGR?` 不再出现，AMFI 反过来把我们发布的
`ApplePMGRNub` 查到了，并通过原版 `readAon` 读到 `0xffffffff` 完成 latch。
（顺带确认 L1-221 的 AON 绑定是有效的：AMFI 读到的正是 `mov w0,#-1; ret`。）

**这一轮走得比以往都远**：

    apfs_log_op_with_proc: disk1s1 mounting volume Data, requested by: init (pid 1)
    handle_mount: disk1s1 vol-uuid: 64C39613-5089-4773-814D-D29709CA3200 ... mount-complete
    load_init_program: attempting to load /usr/appleinternal/sbin/launchd.development
    load_init_program: attempting to load /sbin/launchd
    shared_region: 0xcbff2247f4843b3b [1(launchd)] check_np(0x16f3ecb50)
                   vm_shared_region_start_address() failed
    shared_region: 0xcbff2247f4843b3b [1(launchd)] check_np(0x16f3ec0f0)
                   vm_shared_region_start_address() failed

即：三卷挂载完成、`launchd` 已经被 exec 起来，卡在 **shared region / dyld 共享缓存**
这一步（pid 1 拿不到共享区起始地址），后续所有用户态进程都依赖它。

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
