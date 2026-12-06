#!/usr/bin/env python3
"""Set CMD_CFG_DATA_WR for write transfers: the controller needs the direction bit explicitly.

b109's install boot never wrote a block: `write lba=13631496 n=128 failed status=0xd9ff0000 resp=0x0`,
with the low 16 status bits clear, so neither END_OF_CHAIN nor RESP_TIMEOUT ever came — the transfer
never started. U-Boot's meson driver (drivers/mmc/meson_gx_mmc.c) sets `CMD_CFG_DATA_WR` for
MMC_DATA_WRITE, and meson_gx_mmc.h defines it as BIT(19); this driver only ever read, so it never
needed the bit. Writes do.

Usage: b111-cmd-cfg-data-wr.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

DEF_OLD = 'constexpr uint32_t CMD_CFG_DATA_IO = 1u << 18;'
DEF_NEW = '''constexpr uint32_t CMD_CFG_DATA_IO = 1u << 18;
// The controller does not infer the direction from the command index: U-Boot's meson driver sets
// this bit for MMC_DATA_WRITE (meson_gx_mmc.c, meson_gx_mmc.h: CMD_CFG_DATA_WR = BIT(19)). Without it
// a write never starts and the transfer runs into the poll bound with no status at all.
constexpr uint32_t CMD_CFG_DATA_WR = 1u << 19;'''

SIG_OLD = '''bool sendCommand(uint32_t index, uint32_t arg, RespKind resp, uint32_t blocks,
                 uint32_t *respOut, uint32_t *statusOut)'''
SIG_NEW = '''bool sendCommand(uint32_t index, uint32_t arg, RespKind resp, uint32_t blocks,
                 uint32_t *respOut, uint32_t *statusOut, bool writeData = false)'''

IO_OLD = '''    dataPhys = static_cast<uint32_t>(gDmaPhys);
  }'''
IO_NEW = '''    if (writeData) {
      cmd |= CMD_CFG_DATA_WR;
    }
    dataPhys = static_cast<uint32_t>(gDmaPhys);
  }'''

CALL_OLD = '''    bool ok = sendCommand(n == 1 ? 24 : 25, static_cast<uint32_t>(lba + done),
                          kRespR1, n, &resp, &status);'''
CALL_NEW = '''    bool ok = sendCommand(n == 1 ? 24 : 25, static_cast<uint32_t>(lba + done),
                          kRespR1, n, &resp, &status, true);'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-data-wr')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'CMD_CFG_DATA_WR' in text:
        print('already sets CMD_CFG_DATA_WR')
        return
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    for old, new in ((DEF_OLD, DEF_NEW), (SIG_OLD, SIG_NEW), (IO_OLD, IO_NEW), (CALL_OLD, CALL_NEW)):
        if old not in text:
            raise SystemExit('anchor missing: %r' % old[:70])
        text = text.replace(old, new, 1)
    SOURCE.write_text(text)
    print('write transfers now set CMD_CFG_DATA_WR (BIT 19)')


if __name__ == '__main__':
    main()
