#!/usr/bin/env python3
"""S1: power the VPU domain on exactly as Linux's meson-ee-pwrc does, then read it.

b119 showed the clocks are already on (HHI_VPU_CLK 0x1bc = 0x100, VAPB 0x1f4 = 0x40000101) yet a VPU
read still stalled the bus in b116, so the missing piece is the power domain, not the clocks. Linux's
drivers/pmdomain/amlogic/meson-ee-pwrc.c gives the exact sequence for g12a:

    top_pd  sleep_reg = AO_RTI_GEN_PWR_SLEEP0 (AO 0xe8), sleep_mask = BIT(8)
            iso_reg   = AO_RTI_GEN_PWR_SLEEP0 (AO 0xe8), iso_mask   = BIT(9)
    mem_pd  HHI_VPU_MEM_PD_REG0/1/2 (0x104/0x108/0x134) masks GENMASK(31,0) each,
            HHI_MEM_PD_REG0 (0x100) GENMASK(15,8)

    power_on: clear sleep bit -> clear every mem_pd -> assert resets -> clear iso bit
              -> deassert resets -> enable clocks

Resets come from the meson reset controller at 0xffd01004 (one bit per id, write 0 to assert):
RESET_VIU 5, RESET_VENC 10, RESET_VCBUS 13, RESET_BT656 37, RESET_VENCI 134, RESET_VENCP 135.

Everything is gated by `vpu-on=1` and the VPU read is the last step, so a stall still leaves the
sequence and the before/after register state in the log.

Usage: b120-vpu-power.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- S1: VPU power domain on (mirrors meson-ee-pwrc.c) --------------------
// The clocks were already on in b119, yet touching the VPU stalled the bus (b116): the domain itself
// was still powered down. This performs the sequence Linux's power-domain driver uses for g12a and
// reads the VPU only as the final step, so a stall still leaves the sequence in the log.
void vpuPowerOn()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("vpu-on", &requested, sizeof(requested)) || requested != 1) {
    return;
  }
  OSSharedPtr<IOMemoryMap> aoKeep, hhiKeep, rstKeep, vpuKeep;
  uintptr_t aoMap = mapPhys(0xff800000ULL, 0x1000, aoKeep);
  uintptr_t hhiMap = mapPhys(0xff63c000ULL, 0x1000, hhiKeep);
  uintptr_t rstMap = mapPhys(0xffd00000ULL, 0x1000, rstKeep);
  if (!aoMap || !hhiMap || !rstMap) {
    IOLog("MMC-DIAG: vpu power: a window is not mappable\\n");
    return;
  }
  volatile uint32_t *ao = reinterpret_cast<volatile uint32_t *>(aoMap);
  volatile uint32_t *hhi = reinterpret_cast<volatile uint32_t *>(hhiMap);
  // The reset controller sits at 0xffd01004: one word per 32 ids, 0 asserts, BIT(id) deasserts.
  volatile uint32_t *rst = reinterpret_cast<volatile uint32_t *>(rstMap + 0x1004);

  IOLog("MMC-DIAG: vpu before: AO_E8=%08x AO_EC=%08x MEMPD=%08x VPD0=%08x VPD1=%08x VPD2=%08x\\n",
        ao[0xe8 / 4], ao[0xec / 4], hhi[0x100 / 4], hhi[0x104 / 4], hhi[0x108 / 4],
        hhi[0x134 / 4]);

  // 1. Out of sleep: AO_RTI_GEN_PWR_SLEEP0 bit 8.
  ao[0xe8 / 4] &= ~(1u << 8);
  IODelay(20);
  // 2. Release every VPU memory power-down (HHI_MEM_PD_REG0 bits 15..8, VPU_MEM_PD 0..2 fully).
  hhi[0x100 / 4] &= ~(0xffu << 8);
  hhi[0x104 / 4] = 0;
  hhi[0x108 / 4] = 0;
  hhi[0x134 / 4] = 0;
  IODelay(20);
  // 3. Assert the domain resets while the isolation still holds.
  const uint32_t ids[] = {5, 10, 13, 37, 134, 135};   // VIU, VENC, VCBUS, BT656, VENCI, VENCP
  for (unsigned i = 0; i < sizeof(ids) / sizeof(ids[0]); ++i) {
    rst[ids[i] / 32] &= ~(1u << (ids[i] % 32));
  }
  IODelay(20);
  // 4. Drop isolation (bit 9), then release the resets.
  ao[0xe8 / 4] &= ~(1u << 9);
  IODelay(20);
  for (unsigned i = 0; i < sizeof(ids) / sizeof(ids[0]); ++i) {
    rst[ids[i] / 32] |= (1u << (ids[i] % 32));
  }
  IODelay(20);

  IOLog("MMC-DIAG: vpu after:  AO_E8=%08x AO_EC=%08x MEMPD=%08x VPD0=%08x VPD1=%08x VPD2=%08x "
        "RST=%08x %08x %08x %08x %08x\\n",
        ao[0xe8 / 4], ao[0xec / 4], hhi[0x100 / 4], hhi[0x104 / 4], hhi[0x108 / 4],
        hhi[0x134 / 4], rst[0], rst[1], rst[2], rst[3], rst[4]);

  // 5. Only now touch the VPU: b116 proved this read stalls the bus when the domain is off.
  uintptr_t vpuMap = mapPhys(0xff900000ULL, 0x1000, vpuKeep);
  if (!vpuMap) {
    IOLog("MMC-DIAG: vpu not mappable\\n");
    return;
  }
  const volatile uint32_t *vpu = reinterpret_cast<const volatile uint32_t *>(vpuMap);
  IOLog("MMC-DIAG: vpu read: %08x %08x %08x %08x %08x %08x %08x %08x\\n",
        vpu[0], vpu[1], vpu[2], vpu[3], vpu[4], vpu[5], vpu[6], vpu[7]);
}

'''

CALL_OLD = '''    // S0b: read-only HHI/AO state (hdmi-dump=1); the staged block reads stay behind display-probe.
    hdmiPowerProbe();'''
CALL_NEW = '''    // S0b: read-only HHI/AO state (hdmi-dump=1); the staged block reads stay behind display-probe.
    hdmiPowerProbe();
    // S1: VPU power domain (vpu-on=1); reads the VPU last, so a stall still leaves the log.
    vpuPowerOn();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-vpu-power')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'vpuPowerOn' in text:
        print('already patched')
        return
    if CALL_OLD not in text:
        raise SystemExit('call anchor missing')
    anchor = '// One-block write/read-back at the store base.'
    if anchor not in text:
        raise SystemExit('function anchor missing')
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    text = text.replace(anchor, FUNC + anchor, 1)
    text = text.replace(CALL_OLD, CALL_NEW, 1)
    SOURCE.write_text(text)
    print('S1 added: VPU power domain sequence + final VPU read (vpu-on=1)')


if __name__ == '__main__':
    main()
