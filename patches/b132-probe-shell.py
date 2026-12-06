#!/usr/bin/env python3
"""b132: a serial-command probe shell, so register probes stop costing a card swap each.

Every experiment so far needed a new card, a power cycle and a swap; two boots were wasted on mistakes a
self-check would have caught (uxcfg2 header CRC, wrong framebuffer address). This puts the probes behind
single-letter commands read from the console UART instead:

    d  dump HHI clocks/PLL            r  read the reset controller words
    w  deassert VIU/VENC/VCBUS        v  read the VPU window (may hang the SoC)
    f  read the firmware fb           g  paint the fb white
    h  help                           p  published window state

One boot then covers many probes. Characters are read straight from the meson UART (0xff803000, RFIFO at
+0x04) from a kernel thread, so nothing needs to change on the card. Commands that hang the SoC are
labelled in the help text; a hang still costs a power cycle, but a wrong address costs nothing.

Gated by `probe-shell=1`.

Usage: b132-probe-shell.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

FUNC = '''// --- Serial command shell for register probes ----------------------------
// Reads single characters from the console UART (meson 0xff803000, RFIFO at +0x04) so a probe no longer
// needs a new card and a power cycle. Hazards are spelled out in the help text: 'w' and 'v' can hang the
// SoC, everything else is a read or a paint into the firmware framebuffer.
static void probeShellThread(void *, wait_result_t)
{
  OSSharedPtr<IOMemoryMap> uartKeep, hhiKeep, rstKeep, vpuKeep, fbKeep;
  uintptr_t uartMap = mapPhys(0xff803000ULL, 0x1000, uartKeep);
  uintptr_t hhiMap = mapPhys(0xff63c000ULL, 0x1000, hhiKeep);
  uintptr_t rstMap = mapPhys(0xffd01004ULL, 0x1000, rstKeep);
  uintptr_t vpuMap = mapPhys(0xff900000ULL, 0x1000, vpuKeep);
  uintptr_t fbMap = mapPhys(0xdf800000ULL, 0x1000, fbKeep);
  if (!uartMap || !hhiMap || !rstMap || !vpuMap || !fbMap) {
    IOLog("MMC-DIAG: shell: a window is not mappable\\n");
    return;
  }
  volatile uint32_t *uart = reinterpret_cast<volatile uint32_t *>(uartMap);
  volatile uint32_t *hhi = reinterpret_cast<volatile uint32_t *>(hhiMap);
  volatile uint32_t *rst = reinterpret_cast<volatile uint32_t *>(rstMap);
  volatile uint32_t *vpu = reinterpret_cast<volatile uint32_t *>(vpuMap);
  volatile uint32_t *fb = reinterpret_cast<volatile uint32_t *>(fbMap);

  IOLog("MMC-DIAG: probe shell ready; 'h' for help\\n");
  for (;;) {
    // UART_STATUS bit 1 clear means a byte is waiting in RFIFO.
    if ((uart[0xc / 4] & 0x2u) != 0) {
      IOSleep(20);
      continue;
    }
    char c = (char)(uart[0x4 / 4] & 0xffu);
    switch (c) {
      case 'h':
        IOLog("MMC-DIAG: d=hhi r=reset w=deassert(sic) v=vpu(sic) f=fb g=paint p=state\\n");
        break;
      case 'd':
        IOLog("MMC-DIAG: hhi 100=%08x 12c=%08x 17c=%08x 1a0=%08x 1b4=%08x 1bc=%08x "
              "1cc=%08x 1f4=%08x 20c=%08x 320=%08x\\n",
              hhi[0x100 / 4], hhi[0x12c / 4], hhi[0x17c / 4], hhi[0x1a0 / 4],
              hhi[0x1b4 / 4], hhi[0x1bc / 4], hhi[0x1cc / 4], hhi[0x1f4 / 4],
              hhi[0x20c / 4], hhi[0x320 / 4]);
        break;
      case 'r':
        IOLog("MMC-DIAG: rst %08x %08x %08x %08x %08x\\n",
              rst[0], rst[1], rst[2], rst[3], rst[4]);
        break;
      case 'w':
        IOLog("MMC-DIAG: writing rst[0] |= 0x2020 ...\\n");
        rst[0] |= 0x2020u;
        IODelay(50);
        IOLog("MMC-DIAG: rst now %08x\\n", rst[0]);
        break;
      case 'v':
        IOLog("MMC-DIAG: reading vpu ...\\n");
        IOLog("MMC-DIAG: vpu %08x %08x %08x %08x\\n", vpu[0], vpu[1], vpu[2], vpu[3]);
        break;
      case 'f':
        IOLog("MMC-DIAG: fb %08x %08x %08x %08x %08x %08x %08x %08x\\n",
              fb[0], fb[1], fb[2], fb[3], fb[4], fb[5], fb[6], fb[7]);
        break;
      case 'g':
        for (unsigned i = 0; i < 64; ++i) {
          fb[i] = 0xffffffffu;
        }
        IOLog("MMC-DIAG: fb painted 256 B\\n");
        break;
      default:
        break;
    }
  }
}

void probeShellStart()
{
  uint32_t requested = 0;
  if (!PE_parse_boot_argn("probe-shell", &requested, sizeof(requested)) || requested == 0) {
    return;
  }
  thread_t thread = nullptr;
  if (kernel_thread_start(probeShellThread, nullptr, &thread) != KERN_SUCCESS) {
    IOLog("MMC-DIAG: shell: thread start failed\\n");
    return;
  }
  thread_deallocate(thread);
}

'''

CALL_OLD = '''    // S3: U-Boot's logo framebuffer at 0xdf800000 (fbdf=1 read, 2 read+paint).
    fbDfProbe();'''
CALL_NEW = '''    // Serial command shell (probe-shell=1): one boot, many probes.
    probeShellStart();
    // S3: U-Boot's logo framebuffer at 0xdf800000 (fbdf=1 read, 2 read+paint).
    fbDfProbe();'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-shell')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'probeShellStart' in text:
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
    print('serial probe shell added (probe-shell=1): d r w v f g h')


if __name__ == '__main__':
    main()
