#!/usr/bin/env python3
"""Probe only the always-on display registers first; add HDMI and VPU behind separate levels.

b116 hung the machine at `MMC-DIAG: display vpu 0xff900000:` — reading the VPU block without its power
domain and clocks on stalls the bus, which is what Amlogic does for gated blocks. So the probe becomes
staged and each level needs an explicit boot argument:

    display-probe=1  HHI (0xff63c000) and AOBUS/pwrc (0xff800000) only — always-on buses
    display-probe=2  plus the DW-HDMI transmitter at 0xff600000
    display-probe=3  plus the VPU at 0xff900000 (only after its power domain is known to be on)

Values print on one line: the b116 log split the header from the values, which is why the hang looked
like a truncated line.

Usage: b117-staged-display-probe.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

START = 'void displayProbe()'
END = '// One-block write/read-back at the store base.'

NEW_PROBE = '''void displayProbe()
{
  uint32_t level = 0;
  if (!PE_parse_boot_argn("display-probe", &level, sizeof(level)) || level == 0) {
    return;
  }
  struct Block {
    const char *name;
    uint64_t phys;
    uint32_t bytes;
    uint32_t minLevel;
  } blocks[] = {
      {"hhi", 0xff63c000ULL, 0x1000, 1},        // HHI: clock gates and resets, always on
      {"pwrc", 0xff800000ULL, 0x1000, 1},       // AOBUS sysctrl: VPU/HDMI power domains
      {"hdmi-tx", 0xff600000ULL, 0x1000, 2},    // DW-HDMI; may need its clock first
      {"vpu", 0xff900000ULL, 0x1000, 3},        // VPU: gated, stalling access hangs the bus
  };
  for (unsigned b = 0; b < 4; ++b) {
    if (level < blocks[b].minLevel) {
      continue;
    }
    OSSharedPtr<IOMemoryMap> keep;
    uintptr_t mapped = mapPhys(blocks[b].phys, blocks[b].bytes, keep);
    if (!mapped) {
      IOLog("MMC-DIAG: display %s at 0x%llx not mappable\\n", blocks[b].name,
            (unsigned long long)blocks[b].phys);
      continue;
    }
    const volatile uint32_t *base = reinterpret_cast<const volatile uint32_t *>(mapped);
    // One call: b116 split the header from the values, so a hang looked like a cut-off line.
    IOLog("MMC-DIAG: display %s 0x%llx: %08x %08x %08x %08x %08x %08x %08x %08x\\n",
          blocks[b].name, (unsigned long long)blocks[b].phys,
          base[0], base[1], base[2], base[3], base[4], base[5], base[6], base[7]);
  }
  if (level >= 2) {
    OSSharedPtr<IOMemoryMap> keep;
    uintptr_t mapped = mapPhys(0xff600000ULL, 0x1000, keep);
    if (mapped) {
      const volatile uint32_t *hdmi = reinterpret_cast<const volatile uint32_t *>(mapped);
      IOLog("MMC-DIAG: display hdmi core id=%08x ver=%08x hpd=%08x phy=%08x mode=%08x\\n",
            hdmi[0x00 / 4], hdmi[0x04 / 4], hdmi[0x10 / 4], hdmi[0x14 / 4], hdmi[0x18 / 4]);
    }
  }
}

'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-staged-probe')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'staged' in text and 'minLevel' in text:
        print('already staged')
        return
    start = text.find(START)
    end = text.find(END, start)
    if start < 0 or end < 0:
        raise SystemExit('probe block not found')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text[:start] + NEW_PROBE + text[end:]
    SOURCE.write_text(text)
    print('display probe is staged: 1 = HHI+pwrc, 2 = +hdmi, 3 = +vpu')


if __name__ == '__main__':
    main()
