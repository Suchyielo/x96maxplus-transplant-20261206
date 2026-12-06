#!/usr/bin/env python3
"""b37 second edit: log the kext identifier and the pre-symbol class name.

postModLoad() looks the class name up in sAllClassesDict before it symbolises it,
so b33's crash at postModLoad+0x448 can only be its duplicate-class branch. Both
inputs of that lookup (the kext identifier and the class name) are logged here so
the branch explains itself. getClassNameSymbol() is the raw className pointer and
is still a C string at this point; getClassName() would treat it as an OSSymbol,
which is exactly what faulted in b34.
"""
import sys

TARGET = "/root/unixnu-build/UniXNU-x96maxplus/package/ShengPlatformPower.cpp"

OLD = [
    '\tIOLog("PMGR-BRIDGE: preModLoad\\n");\n',
    "\tvoid *loadHandle = OSMetaClass::preModLoad(g_kernel_kmod_info.name);\n",
    '\tIOLog("PMGR-BRIDGE: preModLoad -> %p\\n", loadHandle);\n',
]

NEW = [
    '\tIOLog("PMGR-BRIDGE: preModLoad(%s)\\n", g_kernel_kmod_info.name);\n',
    "\tvoid *loadHandle = OSMetaClass::preModLoad(g_kernel_kmod_info.name);\n",
    '\tIOLog("PMGR-BRIDGE: preModLoad -> %p\\n", loadHandle);\n',
    "\tif (!loadHandle) {\n",
    "\t\treturn;\n",
    "\t}\n",
]

OLD2 = [
    '\tIOLog("PMGR-BRIDGE: static init done, className %p classSize 0x%x\\n",\n',
    "\t    static_cast<const void *>(ShengPlatformPower::gMetaClass.getClassName()),\n",
    "\t    ShengPlatformPower::gMetaClass.getClassSize());\n",
]

NEW2 = [
    '\tIOLog("PMGR-BRIDGE: static init done, className \'%s\' classSize 0x%x\\n",\n',
    "\t    reinterpret_cast<const char *>(\n",
    "\t        ShengPlatformPower::gMetaClass.getClassNameSymbol()),\n",
    "\t    ShengPlatformPower::gMetaClass.getClassSize());\n",
]


def replace(lines, old, new, where):
    for index in range(len(lines) - len(old) + 1):
        if lines[index:index + len(old)] == old:
            lines[index:index + len(old)] = new
            print("b37: patched %s at line %d" % (where, index + 1))
            return
    sys.exit("b37: %s block not found" % where)


def main():
    with open(TARGET, "r", encoding="utf-8", newline="") as handle:
        lines = handle.readlines()
    if lines and lines[0].endswith("\r\n"):
        sys.exit("b37: target has CRLF line endings, refusing to guess")
    replace(lines, OLD, NEW, "preModLoad")
    replace(lines, OLD2, NEW2, "static init log")
    with open(TARGET, "w", encoding="utf-8", newline="") as handle:
        handle.writelines(lines)
    print("b37: total %d lines" % len(lines))


if __name__ == "__main__":
    main()
