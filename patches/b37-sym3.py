#!/usr/bin/env python3
"""Resolve VAs to symbols in a prelinked kernel: b37-sym3.py <kernel> <va> [<va>...]"""
import subprocess
import sys


def main():
    kernel = sys.argv[1]
    wanted = [int(text, 16) for text in sys.argv[2:]]
    out = subprocess.run(["llvm-nm", "--defined-only", kernel],
                         capture_output=True, text=True, check=True).stdout
    symbols = []
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) != 3:
            continue
        try:
            value = int(parts[0], 16)
        except ValueError:
            continue
        if value >= 0xfffffff000000000:
            symbols.append((value, parts[2]))
    symbols.sort()
    print("%s: %d symbols" % (kernel.rsplit('/', 1)[-1], len(symbols)))
    for address in wanted:
        best = -1
        lo, hi = 0, len(symbols) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if symbols[mid][0] <= address:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        if best < 0:
            print("0x%x  <unmapped>" % address)
            continue
        base, name = symbols[best]
        span = (symbols[best + 1][0] - base) if best + 1 < len(symbols) else 0
        print("0x%x  %s + 0x%x   (span 0x%x)" % (address, name, address - base, span))


if __name__ == "__main__":
    main()
