#!/usr/bin/env python3
"""b37: restore b33's preModLoad -> static init -> postModLoad order, with logs.

Edits /root/unixnu-build/UniXNU-x96maxplus/package/ShengPlatformPower.cpp in
place, asserting the exact old block first so a drift is a hard error.
"""
import sys

TARGET = "/root/unixnu-build/UniXNU-x96maxplus/package/ShengPlatformPower.cpp"

OLD = [
    "\t// b33 aborted inside OSMetaClass::postModLoad (pc = +0x448, lr = +0x274),\n",
    "\t// i.e. while walking the module's meta class links. Nothing here needs the\n",
    "\t// module-registration pair: the class is never looked up by name, it is\n",
    "\t// constructed directly below. Run the static initializers and construct.\n",
    '\tIOLog("PMGR-BRIDGE: meta class ctor\\n");\n',
    "\tsheng_meta_ctor();\n",
    '\tIOLog("PMGR-BRIDGE: constructing provider\\n");\n',
]

NEW = [
    "\t// b36 called the meta class constructor on its own and faulted inside\n",
    "\t// OSMetaClass::OSMetaClass() at +0x30. That constructor only ever runs for a\n",
    "\t// real kext, inside its module-load window: preModLoad() publishes sStalled so\n",
    "\t// the constructor can append this class to sStalled->classes, and postModLoad()\n",
    "\t// then turns the class name into an OSSymbol and records it with its kext\n",
    "\t// (OSMetaClass.cpp: preModLoad, the class constructor, checkModLoad,\n",
    "\t// postModLoad). b37 restores b33's order with one log line per stage, so a\n",
    "\t// failure names the stage it happened in instead of only a pc offset.\n",
    '\tIOLog("PMGR-BRIDGE: preModLoad\\n");\n',
    "\tvoid *loadHandle = OSMetaClass::preModLoad(g_kernel_kmod_info.name);\n",
    '\tIOLog("PMGR-BRIDGE: preModLoad -> %p\\n", loadHandle);\n',
    "\t// The TU initializer is the __GLOBAL__sub_I_* function the compiler emits; it\n",
    "\t// calls MetaClass::MetaClass() with classSize 0x4b8a8. A kernel never runs\n",
    "\t// archive initializers, so it is called here, inside that window.\n",
    "\tsheng_pmgr_static_init();\n",
    '\tIOLog("PMGR-BRIDGE: static init done, className %p classSize 0x%x\\n",\n',
    "\t    static_cast<const void *>(ShengPlatformPower::gMetaClass.getClassName()),\n",
    "\t    ShengPlatformPower::gMetaClass.getClassSize());\n",
    "\tOSReturn loadResult = OSMetaClass::postModLoad(loadHandle);\n",
    '\tIOLog("PMGR-BRIDGE: postModLoad -> 0x%08x\\n", (unsigned)loadResult);\n',
    '\tIOLog("PMGR-BRIDGE: constructing provider\\n");\n',
]


def main():
    with open(TARGET, "r", encoding="utf-8", newline="") as handle:
        lines = handle.readlines()
    if lines and lines[0].endswith("\r\n"):
        sys.exit("b37: target has CRLF line endings, refusing to guess")
    if len(lines) < 131:
        sys.exit("b37: target shrank to %d lines" % len(lines))
    if lines[124:131] != OLD:
        sys.exit("b37: lines 125-131 do not match the b36 block; re-read the file")
    lines[124:131] = NEW
    with open(TARGET, "w", encoding="utf-8", newline="") as handle:
        handle.writelines(lines)
    print("b37: patched %d -> %d lines" % (131, len(lines)))


if __name__ == "__main__":
    main()
