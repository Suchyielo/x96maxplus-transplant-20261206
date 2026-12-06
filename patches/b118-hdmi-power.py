#!/usr/bin/env python3
"""S0 of the display bring-up: report the HHI power/clock state and switch the HDMITX block on.

b116 showed that touching the VPU block hangs the bus, so this step deliberately does not read the VPU.
It does what U-Boot's meson_dw_hdmi_probe() does first and nothing more:

    HHI_MEM_PD_REG0 (0x100) bits 8..15 = HDMITX MEM power-down   -> clear
    HHI_HDMI_CLK_CNTL (0x1cc)          = 0x100                   -> HDMI clock gate on

and prints the surrounding state before and after, including the VPU memory power-down candidates
(HHI 0x1a0/0x1a4) so the next step can decide whether to release them before reading the VPU.

Gated by `hdmitx=1`.

Usage: b118-hdmi-power.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- S0: HDMITX power and clocks -----------------------------------------
// U-Boot's meson_dw_hdmi_probe() clears the HDMITX MEM power-down bits and enables the HDMI clock
// before anything else. The VPU is deliberately not touched: b116 proved that a read of 0xff900000
// without its power domain stalls the bus.
void hdmiPowerProbe()
{
  uint32_t level = 0;
  if (!PE_parse_boot_argn("hdmitx", &level, sizeof(level)) || level == 0) {
    return;
  }
  OSSharedPtr<IOMemoryMap> keep;
  uintptr_t mapped = mapPhys(0xff63c000ULL, 0x1000, keep);
  if (!mapped) {
    IOLog("MMC-DIAG: hdmi hhi not mappable\\n");
    return;
  }
  volatile uint32_t *hhi = reinterpret_cast<volatile uint32_t *>(mapped);
  struct Reg {
    const char *name;
    uint32_t off;
  } regs[] = {
      {"MEM_PD0", 0x100}, {"VPU_PD0", 0x1a0}, {"VPU_PD1", 0x1a4},
      {"HDMI_CLK", 0x1cc}, {"HDMI_PLL", 0x320}, {"VIID_CLK", 0x125},
  };
  IOLog("MMC-DIAG: hdmi before:");
  for (unsigned i = 0; i < sizeof(regs) / sizeof(regs[0]); ++i) {
    IOLog(" %s=%08x", regs[i].name, hhi[regs[i].off / 4]);
  }
  IOLog("\\n");

  // HDMITX MEM out of power down, then the HDMI clock gate.
  hhi[0x100 / 4] &= ~(0xffu << 8);
  hhi[0x1cc / 4] = 0x100;
  IOLog("MMC-DIAG: hdmi applied mem-pd-clear + clk=0x100\\n");

  IOLog("MMC-DIAG: hdmi after:");
  for (unsigned i = 0; i < sizeof(regs) / sizeof(regs[0]); ++i) {
    IOLog(" %s=%08x", regs[i].name, hhi[regs[i].off / 4]);
  }
  IOLog("\\n");
}

'''

CALL_OLD = '''    // `data-store=2` exercises the SD write path without enabling the overlay.
    dataStoreSelfTest();
    displayProbe();'''
CALL_NEW = '''    // `data-store=2` exercises the SD write path without enabling the overlay.
    dataStoreSelfTest();
    // S0: HDMITX power/clock state, then (only with display-probe set) the staged block reads.
    hdmiPowerProbe();
    displayProbe();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-hdmi-power')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'hdmiPowerProbe' in text:
        print('already patched')
        return
    if CALL_OLD not in text:
        raise SystemExit('call anchor missing')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    anchor = '// One-block write/read-back at the store base.'
    if anchor not in text:
        raise SystemExit('function anchor missing')
    text = text.replace(anchor, FUNC + anchor, 1)
    text = text.replace(CALL_OLD, CALL_NEW, 1)
    SOURCE.write_text(text)
    print('S0 added: HHI state dump + HDMITX MEM/clock enable (hdmitx=1)')


if __name__ == '__main__':
    main()
