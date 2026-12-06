#!/usr/bin/env python3
"""b38: stop using the module-load window; promote className to an OSSymbol.

Evidence from b33/b37 (both abort at the same instruction):

  pc 0xfffffff0078945dc = OSMetaClass::postModLoad+0x448, and the disassembly of
  that site is
      ldr x8, [x21, #0x8]   ; orig->reserved
      ldr x0, [x8,  #0x8]   ; orig->reserved->kext
      ldr x8, [x0]          ; <- fault: kext is NULL
      ldr x8, [x8, #0x1d0]  ; OSKext::getIdentifierCString (vtable slot)
  which is the duplicate-class panic message
  ("Kext %s class %s is a duplicate; kext %s already has ..."), reached from the
  branch at postModLoad+0x278 that fires only when
  sAllClassesDict->getObject(me->className) returns an object whose
  getMetaClass() is OSMetaClass's own meta class.

b37's logs prove the window itself is sound: preModLoad returns a live handle and
the constructor produces className 'ShengPlatformPower' with classSize 0x4b8a8.
So the only thing postModLoad is doing for us is turning that C string into an
OSSymbol - and until that happens every getClassName() treats the string bytes as
an object, which is exactly the b34 fault at
OSMetaClass::getClassName+0xc (from IORegistryEntry::copyName+0xa4).

b38 therefore skips preModLoad/postModLoad entirely (so sStalledClassesLock is
never left held) and performs that one conversion itself, at the field offset the
constructor stores it to: OSMetaClass::OSMetaClass+0x48 does
`str x20, [x19, #0x18]`. The write is verified by reading getClassNameSymbol()
back before anything calls getClassName().
"""
import sys

TARGET = "/root/unixnu-build/UniXNU-x96maxplus/package/ShengPlatformPower.cpp"

START = '\tIOLog("PMGR-BRIDGE: preModLoad(%s)\\n", g_kernel_kmod_info.name);\n'
END = '\tIOLog("PMGR-BRIDGE: constructing provider\\n");\n'

NEW = [
    "\t// OSMetaClass::sStalled is file-static (nm: __ZL8sStalled), so it is read\n",
    "\t// through its link-time address. A non-zero value here would mean a previous\n",
    "\t// module load left its window open, which would make the constructor below\n",
    "\t// queue this class for registration.\n",
    "\tuintptr_t stalled = *reinterpret_cast<uintptr_t *>(0xfffffff007b1d110ULL);\n",
    '\tIOLog("PMGR-BRIDGE: sStalled %p\\n", (void *)stalled);\n',
    "\tif (stalled) {\n",
    '\t\tIOLog("PMGR-BRIDGE: window already open, count %u\\n",\n',
    "\t\t    *reinterpret_cast<unsigned *>(stalled + 0x10));\n",
    "\t\treturn;\n",
    "\t}\n",
    "\t// Diagnostic for b33/b37: is this class name already in sAllClassesDict?\n",
    "\t// getMetaClassWithName() is exactly the dictionary lookup postModLoad does.\n",
    "\tconst OSMetaClass *existing = lookup(\"ShengPlatformPower\");\n",
    '\tIOLog("PMGR-BRIDGE: pre-existing class %p\\n", existing);\n',
    "\t// The TU initializer is the __GLOBAL__sub_I_* function the compiler emits; it\n",
    "\t// calls MetaClass::MetaClass() with classSize 0x4b8a8 and `this` in x0. A\n",
    "\t// kernel never runs archive initializers, so it is called here.\n",
    "\tsheng_pmgr_static_init();\n",
    "\tconst void *rawName = ShengPlatformPower::gMetaClass.getClassNameSymbol();\n",
    '\tIOLog("PMGR-BRIDGE: static init done, className %p classSize 0x%x\\n",\n',
    "\t    rawName, ShengPlatformPower::gMetaClass.getClassSize());\n",
    "\tif (ShengPlatformPower::gMetaClass.getClassSize() != 0x4b8a8) {\n",
    '\t\tIOLog("PMGR-BRIDGE: classSize wrong, refusing to publish\\n");\n',
    "\t\treturn;\n",
    "\t}\n",
    "\t// Promote the constructor's C-string className to a real OSSymbol: what\n",
    "\t// postModLoad would have done. Offset 0x18 is the field the constructor\n",
    "\t// stores it to (OSMetaClass::OSMetaClass+0x48: str x20, [x19, #0x18]).\n",
    "\tconst OSSymbol *selfName = OSSymbol::withCString(\"ShengPlatformPower\");\n",
    "\tif (!selfName) {\n",
    '\t\tIOLog("PMGR-BRIDGE: no symbol for the class name\\n");\n',
    "\t\treturn;\n",
    "\t}\n",
    "\t*reinterpret_cast<const OSSymbol **>(reinterpret_cast<char *>(\n",
    "\t    &ShengPlatformPower::gMetaClass) + 0x18) = selfName;\n",
    "\tif (ShengPlatformPower::gMetaClass.getClassNameSymbol() != selfName) {\n",
    '\t\tIOLog("PMGR-BRIDGE: className patch did not land\\n");\n',
    "\t\treturn;\n",
    "\t}\n",
    '\tIOLog("PMGR-BRIDGE: className now \'%s\' (%p)\\n",\n',
    "\t    ShengPlatformPower::gMetaClass.getClassName(), (const void *)selfName);\n",
    '\tIOLog("PMGR-BRIDGE: constructing provider\\n");\n',
]


def main():
    with open(TARGET, "r", encoding="utf-8", newline="") as handle:
        lines = handle.readlines()
    if lines and lines[0].endswith("\r\n"):
        sys.exit("b38: target has CRLF line endings")
    start = end = None
    for index, line in enumerate(lines):
        if line == START:
            start = index
        elif line == END:
            end = index
            break
    if start is None or end is None or end <= start:
        sys.exit("b38: could not locate the b37 stage block")
    print("b38: replacing lines %d..%d" % (start + 1, end))
    lines[start:end + 1] = NEW
    with open(TARGET, "w", encoding="utf-8", newline="") as handle:
        handle.writelines(lines)
    print("b38: total %d lines" % len(lines))


if __name__ == "__main__":
    main()
