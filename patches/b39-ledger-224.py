#!/usr/bin/env python3
"""Append L1-222..L1-224 (rounds b33..b36) to the L1 ledger.

Every crash pc/lr below was resolved against the kernel that produced it, with
llvm-nm's output from the prelinked image itself. Note for this script: the
PRELINKED SEGMENTS MAKE llvm-nm REPORT s/S, NEVER t/T, so a symbol resolver must
select by address (>= 0xfffffff000000000) instead of by symbol kind.
"""
import hashlib
from pathlib import Path

PATH = Path('/mnt/d/caogao/wp9/probeL1-说明.txt')
old = PATH.read_bytes()
prefix_sha = hashlib.sha256(old).hexdigest()
prefix_size = len(old)

SECTION = """L1-222  b33 三段模块装载顺序：崩溃点解析到 postModLoad 的“重复类”panic 分支
----------------------------------------------------------------

**做法**：在 bsd_init 里按真实 kext 装载的顺序手工开窗——

    preModLoad(g_kernel_kmod_info.name)  ->  __GLOBAL__sub_I_ShengPlatformPower.cpp
    ->  postModLoad(handle)

`_sheng_pmgr_run` 的反汇编可以直接读出这三步（b33 内核
`kernel32-prelinked.macho`，sha256 前 16 `d7b4e736e8298a3c`）：

    0xfffffff0079e952c  bl OSKextLoadKextWithIdentifier
    0xfffffff0079e9628  bl OSMetaClass::preModLoad(char const*)
    0xfffffff0079e9634  bl __GLOBAL__sub_I_ShengPlatformPower.cpp
    0xfffffff0079e963c  bl OSMetaClass::postModLoad(void*)

**串口只吐一行就崩**：

    PMGR-BRIDGE: ApplePMGR load 0x00000000
    panic: Kernel data abort. at pc 0xfffffff0078945dc, lr 0xfffffff007894408

**符号化（对同一内核的 nm 表）**：

    pc 0xfffffff0078945dc  OSMetaClass::postModLoad(void*) + 0x448
    lr 0xfffffff007894408  OSMetaClass::postModLoad(void*) + 0x274

**故障指令逐条读出来是这一串**（postModLoad 内，尾部的冷路径）：

    +0x434  ldr x8, [x22, #0x110]   ; x8 = sStalled
    +0x438  ldr x19, [x8]           ; 第 1 个 panic 实参
    +0x43c  ldr x20, [x24, #0x18]   ; me->className
    +0x440  ldr x8, [x21, #0x8]     ; orig->reserved
    +0x444  ldr x0, [x8,  #0x8]     ; orig->reserved->kext
    +0x448  ldr x8, [x0]            ; 崩：kext 为 NULL
    +0x44c  ldr x8, [x8, #0x1d0]    ; OSKext::getIdentifierCString（虚表槽）
    +0x450  blr x8
    +0x474  bl panic

**这条 panic 只有一个来源**（OSMetaClass.cpp 第一遍扫描）：

    panic("OSMetaClass: Kext %s class %s is a duplicate;"
          " kext %s already has a class by that name.",
          sStalled->kextIdentifier, (const char *)me->className,
          ((OSKext *)orig->reserved->kext)->getIdentifierCString());

进入它的条件是 postModLoad+0x210 的 `b.eq`：先
`sAllClassesDict->getObject((const char *)me->className)`，返回非空、且该对象的
`getMetaClass()` 等于 `&OSMetaClass::metaClass`（即 `__ZL16sOSMetaClassMeta`，
`0xfffffff007b1d0e8`），于是 OSDynamicCast 成功 -> 判为重复 -> 拼 panic 消息时
`reserved->kext` 是 NULL，先崩在取 kext 标识符这一步，panic 文本因此没打出来。

**结论（b33 这一轮的可用事实）**：三段顺序本身没走错，`preModLoad` 之后窗口是开的；
崩在“这个名字已经在类字典里”的分支，而且那个已有类的 `reserved->kext` 为 NULL。
下一轮必须把这两点（类名字符串、字典里到底有没有它）打成日志，否则只能继续猜。

----------------------------------------------------------------

L1-223  b34 桥主体跑通 + b35 修饰名笔误的自证与撤回
----------------------------------------------------------------

**b34（内核 `kernel33-prelinked.macho`，前 16 `199547080521fa5b`）串口**：

    PMGR-BRIDGE: ApplePMGR load 0x00000000
    PMGR-BRIDGE: static init
    PMGR-BRIDGE: constructing provider
    PMGR-BRIDGE: provider 0xfffffffa9b579000 description 0xfffffff2849c03a0
    PMGR-BRIDGE: original AON read 0xffffffff write 0xffffffff read 0xffffffff
    panic: Kernel data abort. at pc 0xfffffff007894088, lr 0xfffffff0078f70b8

符号化：

    pc  OSMetaClass::getClassName() const + 0xc
    lr  IORegistryEntry::copyName(IORegistryPlane const*) + 0xa4

**这一轮的分量**：继承原版 `ApplePMGR`（0x4b8a8）的 provider 已经能按原版工厂造出
nub（`provider 0xfffffffa9b579000`），并成功走到原版 `readAon/writeAon`
（`0xffffffff` / 空写 / `0xffffffff`，正是 L1-221 断言的 `mov w0,#-1; ret` 与 `ret`）。
也就是说桥的**尺寸、布局、工厂绑定、AON 通路全部成立**，剩下的只是元类。

**为什么崩在 getClassName**：元类构造函数把类名指针原样存进 `className`
（源码注释写明这是 C 字符串，直到 postModLoad 才换成 OSSymbol）：

    OSMetaClass::OSMetaClass+0x48   str x20, [x19, #0x18]   ; className = inClassName

而 `getClassName()` 的实现是 `return className->getCStringNoCopy();`，即**把类名字符
串的前 8 字节当成对象虚表指针**去解引用。`IORegistryEntry::copyName()` 在把 provider
挂进注册表时会调它，于是 +0xc 处读 `[className]` 直接数据中止。
结论：b34 的崩不是“元类没构造”，而是“类名还是 C 字符串”。

**b35 记录并撤回**：这一轮我按 `__ZN18ShengPlatformPower9MetaClassC2Ev`
去找构造函数，把类名长度数错成 8（`8MetaClass`），得出“编译器没发射构造器”的结论。
实际长度是 **9**。对 `ShengPlatformPower.o` 复核（`llvm-nm`）：

    T __ZN18ShengPlatformPower9MetaClassC1Ev   0x0    (C1)
    T __ZN18ShengPlatformPower9MetaClassC2Ev   0xac   (C2)

并且翻译单元的静态初始化器确实引用它——

    __GLOBAL__sub_I_ShengPlatformPower.cpp (0x1144):
        adrp/add x0 = &gMetaClass        ; this
        adrp/add x1 = 类名字符串
        adrp + ldr x2 = &ApplePMGR::gMetaClass
        mov w3,#0xb8a8 ; movk w3,#4,lsl16 = 0x4b8a8   ; classSize
        bl  MetaClass::C1Ev

因此“构造器不存在、gMetaClass 恒为零”的结论**作废**，改为 L1-224 的调用约定问题。
教训：修饰名要逐个字符核对；`.o` 的 nm 表是可以直接证伪判断的。

----------------------------------------------------------------

L1-224  b36 裸调元类构造器崩在基类 +0x30：调用约定丢了 `this`
----------------------------------------------------------------

**b36（内核 `kernel36-prelinked.macho`，前 16 `dd24b01e528a42d2`）**：

    PMGR-BRIDGE: ApplePMGR load 0x00000000
    PMGR-BRIDGE: meta class ctor
    panic: Kernel data abort. at pc 0xfffffff007893b4c, lr 0xfffffff0079e93ec

符号化：

    pc  OSMetaClass::OSMetaClass(char const*, OSMetaClass const*, unsigned int) + 0x30
    lr  ShengPlatformPower::MetaClass::MetaClass() + 0x24

**+0x30 是哪条指令**：

    0xfffffff007893b40  mov x19, x0        ; this
    0xfffffff007893b4c  str x8, [x0]       ; 写虚表指针到 *this  <-- 崩在这
    0xfffffff007893b50  stp w3, wzr, [x0,#0x20]   ; classSize, instanceCount
    0xfffffff007893b54  str x2, [x0, #0x10]       ; superClassLink

**根因**：b36 把构造函数声明成 `void sheng_meta_ctor(void)` 再 `__asm__` 别名到
`MetaClass::C2Ev`。C++ 的 `this` 是隐式第一参数（x0），这样调用时 x0 里是**调用点残留
的任意值**，于是构造函数的第一条写内存指令就把虚表指针写到野地址。
这不是“元类必须在 preModLoad 窗口内构造”的证据——窗口只影响**登记**，不影响能否构造。

**这一轮的通用规则**：直接调用 C++ 成员函数别名时必须自己给出 `this`，或者改为调用
带 `this` 的翻译单元静态初始化器（它自己 `adrp x0, &gMetaClass`）。b36 之后的每一轮
都用后者。

**顺带确认的方法学**：预链接后的 Mach-O 里 `llvm-nm` 不再给 `t/T`，全部落在
`s/S`；按符号种类过滤会得到 0 条，必须按地址区间（`>= 0xfffffff000000000`）筛。
另外 `wp9` 里的 `kernelNN-prelinked.macho` 文件名对 b33、b34 是**错位**的
（b33 的产物叫 `kernel32-...`，b34 的叫 `kernel33-...`），认内核要按 sha256 前 16
比对第 10 节的表，不要按文件名。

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
