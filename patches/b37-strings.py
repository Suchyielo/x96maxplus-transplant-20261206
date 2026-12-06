#!/usr/bin/env python3
"""Dump the c-string table region used by sheng_pmgr_run in a prelinked kernel."""
import sys

SEGMENTS = [
    (0xfffffff007004000, 0x160000, 0x0, '__TEXT'),
    (0xfffffff007164000, 0xdc000, 0x160000, '__DATA_CONST'),
    (0xfffffff007240000, 0x7bc000, 0x23c000, '__TEXT_EXEC'),
    (0xfffffff00427c000, 0x6a4000, 0x117b000, '__PRELINK_TEXT'),
    (0xfffffff008254000, 0x78000, 0x3057000, '__PRELINK_INFO'),
    (0xfffffff004920000, 0x1380000, 0x181f000, '__PLK_TEXT_EXEC'),
    (0xfffffff006adc000, 0x154000, 0x2f03000, '__PRELINK_DATA'),
    (0xfffffff005ca0000, 0x364000, 0x2b9f000, '__PLK_DATA_CONST'),
]


def to_offset(va):
    for start, size, fileoff, name in SEGMENTS:
        if start <= va < start + size:
            return fileoff + (va - start)
    raise SystemExit('unmapped VA {0:#x}'.format(va))


def main():
    path = sys.argv[1]
    base = int(sys.argv[2], 16)
    low = int(sys.argv[3], 16)
    high = int(sys.argv[4], 16)
    data = open(path, 'rb').read()
    start = to_offset(base + low)
    chunk = data[start:start + (high - low)]
    for piece in chunk.split(b'\x00'):
        if not piece:
            continue
        try:
            text = piece.decode('utf-8')
        except UnicodeDecodeError:
            continue
        if text.isprintable():
            print(text)


if __name__ == '__main__':
    main()
