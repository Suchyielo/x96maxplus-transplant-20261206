#!/usr/bin/env python3
"""Make the SD write sequence tolerate a programming card: max response timeout, patient CMD13 polling.

b113's self test: the read works, the write command is accepted (`resp=0x400900` decodes to
READY_FOR_DATA=1, CURRENT_STATE=4 (TRAN), ILLEGAL_COMMAND on the follow-up), but the card then answered
no CMD13 at all and never reported ready. Two driver defects explain that:

  * the controller's response timeout field (SD_EMMC_CFG bits 11..8) was never programmed, so a card
    that holds the line while it programs is reported as a timeout;
  * the busy wait gave up on the first CMD13 that did not answer, instead of retrying while the card
    is writing flash.

The write path now raises the response timeout before the command and polls CMD13 with spaced retries
for about a second, counting how many answers it got so the log distinguishes "card busy" from "card
gone".

Usage: b114-write-timeout-and-busy-poll.py [--revert]
"""
import shutil
import sys
from pathlib import Path

SOURCE = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')

# 1. Response timeout field: 4 bits at 8..11 of SD_EMMC_CFG. Set it to the maximum before writes.
CMD_OLD = '''    if (n > 1) {
      // ACMD23 (through CMD55) tells the card how many blocks this write covers; Linux sends it before
      // every multi-block write and the SD spec makes the count apply to the following CMD25.'''
CMD_NEW = '''    {
      // A card that is programming holds its response line far longer than the reset default this
      // field carries; without programming it, a busy card reads as a timeout.
      uint32_t cfg = read32(gControllerBase, SD_EMMC_CFG);
      cfg = (cfg & ~CFG_RESP_TIMEOUT_MASK) | CFG_RESP_TIMEOUT_MAX;
      write32(gControllerBase, SD_EMMC_CFG, cfg);
    }
    if (n > 1) {
      // ACMD23 (through CMD55) tells the card how many blocks this write covers; Linux sends it before
      // every multi-block write and the SD spec makes the count apply to the following CMD25.'''

# 2. Constants for the field.
DEF_OLD = 'constexpr uint32_t CFG_BL_LEN_512 = 9u << 4;'
DEF_NEW = '''constexpr uint32_t CFG_BL_LEN_512 = 9u << 4;
constexpr uint32_t CFG_RESP_TIMEOUT_MASK = 0xfu << 8;
constexpr uint32_t CFG_RESP_TIMEOUT_MAX = 0xfu << 8;   // ~ a second at 400 kHz, ~10 ms at 50 MHz'''

# 3. Patient busy wait: retry through unanswered CMD13, and report how often the card answered.
WAIT_OLD = '''    uint32_t ready = 0;
    for (unsigned attempt = 0; attempt < 200; ++attempt) {
      uint32_t r13 = 0, s13 = 0;
      if (!sendCommand(13, gRca << 16, kRespR1, 0, &r13, &s13)) {
        break;
      }
      ready = (r13 >> 8) & 1;
      if (ready) {
        break;
      }
      spinPause(2000);
    }
    if (!ready) {
      IOLog("MMC-DIAG: write lba=%llu n=%u completed but the card never reported READY_FOR_DATA\\n",
            lba + done, n);
      return false;
    }'''
WAIT_NEW = '''    uint32_t ready = 0;
    unsigned answers = 0, silent = 0, state = 0xf;
    for (unsigned attempt = 0; attempt < 400; ++attempt) {
      uint32_t r13 = 0, s13 = 0;
      if (sendCommand(13, gRca << 16, kRespR1, 0, &r13, &s13)) {
        answers++;
        state = (r13 >> 9) & 0xf;
        ready = (r13 >> 8) & 1;
        if (ready) {
          break;
        }
      } else {
        // A programming card may not answer at all; that is information, not a reason to give up.
        silent++;
      }
      spinPause(5000);
    }
    if (!ready) {
      IOLog("MMC-DIAG: write lba=%llu n=%u completed but READY_FOR_DATA never came "
            "(answers=%u silent=%u last state=%u)\\n",
            lba + done, n, answers, silent, state);
      return false;
    }'''


def main():
    backup = SOURCE.with_suffix('.cpp.before-write-timeout')
    if '--revert' in sys.argv:
        if backup.exists():
            shutil.copyfile(backup, SOURCE)
            print('reverted')
        return
    text = SOURCE.read_text()
    if 'CFG_RESP_TIMEOUT_MAX' in text:
        print('already patched')
        return
    if not backup.exists():
        shutil.copyfile(SOURCE, backup)
    for old, new in ((DEF_OLD, DEF_NEW), (CMD_OLD, CMD_NEW), (WAIT_OLD, WAIT_NEW)):
        if old not in text:
            raise SystemExit('anchor missing: %r' % old[:70])
        text = text.replace(old, new, 1)
    SOURCE.write_text(text)
    print('write path: response timeout maxed, busy wait retries silent CMD13')


if __name__ == '__main__':
    main()
