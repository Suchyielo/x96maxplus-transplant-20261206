#!/usr/bin/env python3
"""Read-only HHI/AO dump: stop writing registers until the exact bits are known.

b118 wrote HHI_HDMI_CLK_CNTL = 0x100 blindly and eight PineBoard processes crashed afterwards (zero in
b116/b117), so the write, not the read, is the suspect. This step writes nothing and reports the whole
set the power/clock sequence needs, using the real definitions from Linux's g12a clock driver:

    HHI_VPU_CLKC_CNTL 0x1b4   HHI_VPU_CLK_CNTL 0x1bc
    HHI_VAPBCLK_CNTL  0x1f4   HHI_VPU_CLKB_CNTL 0x20c
    HHI_HDMI_CLK_CNTL 0x1cc   HHI_HDMI_PLL_CNTL 0x320
    HHI_VID_CLK_CNTL  0x17c   HHI_VIID_CLK_CNTL 0x12c
    HHI_MEM_PD_REG0   0x100   HHI_VID_PLL_CLK_DIV 0x1a0
    AO sysctrl 0xff800000 offsets 0x00..0x20 (power domain control)

Gated by `hdmi-dump=1`.

Usage: b119-hhi-dump.py [--revert]
"""
import re
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

NEW = '''// --- S0b: read-only HHI/AO state -----------------------------------------
// b118 wrote HHI_HDMI_CLK_CNTL blindly and eight PineBoard processes crashed afterwards, so nothing is
// written here. Register names and offsets come from Linux's g12a clock driver (drivers/clk/meson/g12a.c)
// and the DW-HDMI glue; the AO window holds the power-domain control the VPU needs before it can be read.
void hdmiPowerProbe()
{
  uint32_t level = 0;
  if (!PE_parse_boot_argn("hdmi-dump", &level, sizeof(level)) || level == 0) {
    return;
  }
  struct Reg {
    const char *name;
    uint32_t off;
  } regs[] = {
      {"MEM_PD0", 0x100},     {"VID_PLL_DIV", 0x1a0}, {"VIID_CLK", 0x12c},
      {"VID_CLK", 0x17c},     {"VPU_CLKC", 0x1b4},    {"VPU_CLK", 0x1bc},
      {"HDMI_CLK", 0x1cc},    {"VAPBCLK", 0x1f4},     {"VPU_CLKB", 0x20c},
      {"HDMI_PLL", 0x320},    {"HDMI_PLL2", 0x324},   {"HDMI_PLL7", 0x338},
  };
  OSSharedPtr<IOMemoryMap> keep;
  uintptr_t mapped = mapPhys(0xff63c000ULL, 0x1000, keep);
  if (!mapped) {
    IOLog("MMC-DIAG: hhmi not mappable\\n");
    return;
  }
  const volatile uint32_t *hhi = reinterpret_cast<const volatile uint32_t *>(mapped);
  for (unsigned i = 0; i < sizeof(regs) / sizeof(regs[0]); ++i) {
    IOLog("MMC-DIAG: hhi %-12s(%03x)=%08x\\n", regs[i].name, regs[i].off,
          hhi[regs[i].off / 4]);
  }
  OSSharedPtr<IOMemoryMap> aokeep;
  uintptr_t aoMapped = mapPhys(0xff800000ULL, 0x1000, aokeep);
  if (!aoMapped) {
    IOLog("MMC-DIAG: ao not mappable\\n");
    return;
  }
  const volatile uint32_t *ao = reinterpret_cast<const volatile uint32_t *>(aoMapped);
  IOLog("MMC-DIAG: ao %08x %08x %08x %08x %08x %08x %08x %08x %08x\\n",
        ao[0], ao[1], ao[2], ao[3], ao[4], ao[5], ao[6], ao[7], ao[8]);
}

'''

CALL_OLD = '''    // S0: HDMITX power/clock state, then (only with display-probe set) the staged block reads.
    hdmiPowerProbe();'''
CALL_NEW = '''    // S0b: read-only HHI/AO state (hdmi-dump=1); the staged block reads stay behind display-probe.
    hdmiPowerProbe();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-hhi-dump')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'hdmi-dump' in text:
        print('already read-only dump')
        return
    start = text.find('// --- S0: HDMITX power and clocks')
    end = text.find('// One-block write/read-back at the store base.', start)
    if start < 0 or end < 0:
        raise SystemExit('probe block not found')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text[:start] + NEW + text[end:]
    text = text.replace(CALL_OLD, CALL_NEW, 1)
    SOURCE.write_text(text)
    print('S0b: read-only HHI/AO dump (hdmi-dump=1), no writes')


if __name__ == '__main__':
    main()
