#!/usr/bin/env python3
"""Resolve crash PCs and bridge symbols in a prelinked kernel via llvm-nm."""
import subprocess
import sys

KERNEL = ("/root/unixnu-build/UniXNU/out/x96maxplus/ipados-17.7.11-21H461/"
          "x96maxplus/kernel/kernel.macho")

QUERIES = [
    ("b33 pc", 0xfffffff0078945dc),
    ("b33 lr", 0xfffffff007894408),
    ("b34 pc", 0xfffffff007894088),
    ("b34 lr", 0xfffffff0078f70b8),
    ("b36 pc", 0xfffffff007893b4c),
    ("b36 lr", 0xfffffff0079e93ec),
]

WANTED = [
    "OSMetaClass::preModLoad",
    "OSMetaClass::postModLoad",
    "OSMetaClass::checkModLoad",
    "OSMetaClass::OSMetaClass(",
    "OSMetaClass::getClassName",
    "OSMetaClass::instanceConstructed",
    "sheng_pmgr_run",
    "sheng_pmgr_static_init",
    "ShengPlatformPower",
]


def main():
    out = subprocess.run(["llvm-nm", "-n", "--defined-only", KERNEL],
                         capture_output=True, text=True, check=True).stdout
    symbols = []
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) != 3:
            continue
        address, _kind, name = parts
        try:
            value = int(address, 16)
        except ValueError:
            continue
        # Prelinked segments make llvm-nm report 's'/'S' instead of 't'/'T',
        # so select by address space rather than by symbol kind.
        if value < 0xfffffff000000000:
            continue
        symbols.append((value, name))
    symbols.sort()
    print("text symbols: %d" % len(symbols))

    def containing(address):
        lo, hi = 0, len(symbols) - 1
        best = None
        while lo <= hi:
            mid = (lo + hi) // 2
            if symbols[mid][0] <= address:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        if best is None:
            return None
        return symbols[best], symbols[best + 1][0] - symbols[best][0]

    print("---- crash pcs ----")
    for label, address in QUERIES:
        hit = containing(address)
        if hit is None:
            print("%-8s 0x%x  <no symbol>" % (label, address))
            continue
        (base, name), span = hit
        print("%-8s 0x%x  %s + 0x%x   (symbol span 0x%x)"
              % (label, address, name, address - base, span))

    print("---- wanted ----")
    for want in WANTED:
        hits = [(addr, name) for addr, name in symbols if want in name]
        if not hits:
            print("%-32s not found" % want)
        for addr, name in hits[:8]:
            print("0x%016x  %s" % (addr, name))


if __name__ == "__main__":
    main()
