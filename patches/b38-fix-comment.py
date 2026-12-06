#!/usr/bin/env python3
"""b38: replace the now-stale b36/b37 comment block above the stage code."""
import sys

TARGET = "/root/unixnu-build/UniXNU-x96maxplus/package/ShengPlatformPower.cpp"

OLD = [
    "\t// b36 called the meta class constructor on its own and faulted inside\n",
    "\t// OSMetaClass::OSMetaClass() at +0x30. That constructor only ever runs for a\n",
    "\t// real kext, inside its module-load window: preModLoad() publishes sStalled so\n",
    "\t// the constructor can append this class to sStalled->classes, and postModLoad()\n",
    "\t// then turns the class name into an OSSymbol and records it with its kext\n",
    "\t// (OSMetaClass.cpp: preModLoad, the class constructor, checkModLoad,\n",
    "\t// postModLoad). b37 restores b33's order with one log line per stage, so a\n",
    "\t// failure names the stage it happened in instead of only a pc offset.\n",
]

NEW = [
    "\t// b33 and b37 both ran preModLoad, the constructor, postModLoad, and both died\n",
    "\t// at postModLoad+0x448: the duplicate-class panic message dereferencing\n",
    "\t// orig->reserved->kext, which is NULL. b37's logs show the constructor itself\n",
    "\t// is fine (className 'ShengPlatformPower', classSize 0x4b8a8), so the window is\n",
    "\t// not the problem - registration is. b38 does not open the window at all\n",
    "\t// (nothing stays locked) and performs postModLoad's one useful action - the\n",
    "\t// C-string className to OSSymbol promotion - locally, below.\n",
]


def main():
    with open(TARGET, "r", encoding="utf-8", newline="") as handle:
        lines = handle.readlines()
    for index in range(len(lines) - len(OLD) + 1):
        if lines[index:index + len(OLD)] == OLD:
            lines[index:index + len(OLD)] = NEW
            with open(TARGET, "w", encoding="utf-8", newline="") as handle:
                handle.writelines(lines)
            print("b38: comment block replaced at line %d" % (index + 1))
            return
    sys.exit("b38: comment block not found")


if __name__ == "__main__":
    main()
