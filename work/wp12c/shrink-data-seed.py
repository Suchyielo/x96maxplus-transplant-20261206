#!/usr/bin/env python3
"""Shrink a packed Data seed (DBRDISK1) to a smaller APFS container size.

Session tool derived from UniXNU scripts/seed-data-grow.py (same attach /
wait / verify machinery, copied in shape): the grow tool refuses target <=
current size and sizes below 3 GiB; this variant resizes the container DOWN
to --gib N (explicit byte size to diskutil), truncates, and repacks. The
volume UUID and container UUID are asserted unchanged. BASE is not modified.

  shrink-data-seed.py --gib 2 --expect-volume-uuid <UUID> BASE.dbr OUTPUT.dbr
"""
import argparse
import json
import plistlib
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'drivers/DarwinBoot/Test'))
import packed_ramdisk

GIB = 1024**3
MIB = 1024**2


def run(*args):
    try:
        return subprocess.run(args, check=True, capture_output=True, text=True).stdout
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stdout or '')
        sys.stderr.write(error.stderr or '')
        raise


def attached_devices(attached):
    """Identify raw media by entity type, independent of hdiutil's device ordering."""
    container_hint = 'EF57347C-0000-11AA-AA11-00306543ECAC'
    physical, containers = set(), set()
    for entry in attached.get('system-entities', []):
        device = entry.get('dev-entry', '')
        if not re.fullmatch(r'/dev/disk\d+', device):
            continue
        if entry.get('content-hint', '').upper() == container_hint:
            containers.add(device.removeprefix('/dev/'))
        else:
            physical.add(device.removeprefix('/dev/'))
    if len(physical) != 1 or len(containers) > 1:
        sys.exit(f'Unexpected raw image attachment: physical={sorted(physical)}, containers={sorted(containers)}')
    return physical.pop(), next(iter(containers), None)


def wait_for_container(store, expected_uuid, timeout=30, reference=None):
    """Wait for APFS publication and bind only to the attached image's physical store."""
    deadline = time.monotonic() + timeout
    observed = 'none'
    print(f'Waiting for APFS container - physical store {store} - UUID {expected_uuid}', flush=True)
    while True:
        try:
            listing = plistlib.loads(subprocess.check_output(
                ['diskutil', 'apfs', 'list', '-plist', reference or store],
                timeout=min(10, max(0.1, deadline - time.monotonic()))))
            containers = listing.get('Containers', [])
            matches = [entry for entry in containers if any(
                physical.get('DeviceIdentifier') == store for physical in entry.get('PhysicalStores', []))]
            if len(matches) > 1:
                sys.exit(f'Multiple APFS containers claim the attached physical store {store}')
            if matches:
                entry = matches[0]
                if entry.get('APFSContainerUUID', '').lower() != expected_uuid.lower():
                    sys.exit(f'APFS UUID mismatch on {store}: expected {expected_uuid}, '
                             f'found {entry.get("APFSContainerUUID", "missing")}')
                container = entry['ContainerReference']
                print(f'APFS container ready - {container} - physical store {store}', flush=True)
                return container
            observed = ', '.join(f'{entry.get("ContainerReference", "?")}:' + '/'.join(
                physical.get('DeviceIdentifier', '?') for physical in entry.get('PhysicalStores', []))
                for entry in containers) or 'none'
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            observed = f'diskutil query failed ({type(error).__name__})'
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            sys.exit(f'No APFS container found on attached physical store {store} after {timeout}s; '
                     f'expected UUID {expected_uuid}; observed {observed}')
        time.sleep(min(0.5, remaining))


def container_volumes(container):
    listing = plistlib.loads(run('diskutil', 'apfs', 'list', '-plist', container).encode())
    for entry in listing.get('Containers', []):
        if entry.get('ContainerReference') == container:
            return entry.get('Volumes', [])
    sys.exit(f'Container {container} not found in its own listing')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--gib', type=int, required=True)
    parser.add_argument('--expect-volume-uuid', required=True)
    parser.add_argument('base', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        sys.exit('Refuse to overwrite ' + str(args.output))
    target = args.gib * GIB
    blob = args.base.read_bytes()
    logical, extents = packed_ramdisk.regions(blob)
    if target >= logical:
        sys.exit(f'Target {target} is not smaller than the seed logical size {logical}; this tool only shrinks')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='data-shrink-', dir=args.output.parent) as scratch:
        raw = Path(scratch) / 'seed.raw'
        with raw.open('wb') as handle:
            handle.truncate(logical)
            for offset, data in extents:
                handle.seek(offset)
                handle.write(data)
        with raw.open('rb') as handle:
            header = handle.read(4096)
        if header[32:36] != b'NXSB':
            sys.exit('The seed does not start with an APFS container')
        container_uuid = str(uuid.UUID(bytes=header[72:88]))
        attached = plistlib.loads(run('hdiutil', 'attach', '-imagekey', 'diskimage-class=CRawDiskImage',
                                      '-nomount', '-nobrowse', '-plist', str(raw)).encode())
        store, reference = attached_devices(attached)
        try:
            container = wait_for_container(store, container_uuid, reference=reference)
            volumes = container_volumes(container)
            found = [v.get('APFSVolumeUUID', '') for v in volumes]
            if args.expect_volume_uuid.lower() not in [u.lower() for u in found]:
                sys.exit(f'Data volume UUID {args.expect_volume_uuid} not in container volumes {found}')
            print(f'Volume UUID verified in container: {args.expect_volume_uuid}', flush=True)
            print(f'Shrinking APFS container - {container} - target {args.gib} GiB ({target} bytes)', flush=True)
            run('diskutil', 'apfs', 'resizeContainer', container, f'{target}b')
        finally:
            subprocess.run(['hdiutil', 'detach', store, '-force'], capture_output=True, check=True)
        with raw.open('r+b') as handle:
            handle.truncate(target)
        with raw.open('rb') as handle:
            header = handle.read(4096)
        if header[32:36] != b'NXSB':
            sys.exit('The shrunk image does not start with an APFS container')
        if str(uuid.UUID(bytes=header[72:88])) != container_uuid:
            sys.exit('The shrunk image has a different APFS container UUID')
        block_size = int.from_bytes(header[36:40], 'little')
        blocks = int.from_bytes(header[40:48], 'little')
        if block_size != 4096 or blocks * block_size > target or blocks * block_size < target - 64 * MIB:
            sys.exit(f'The container is {blocks * block_size} bytes, not the {target} asked for')
        metadata = packed_ramdisk.pack(raw, args.output)
    out_logical, _ = packed_ramdisk.regions(args.output.read_bytes())
    if out_logical != target:
        sys.exit(f'Packed output logical size {out_logical} != target {target}')
    report = dict(base=str(args.base), gib=args.gib, container_uuid=container_uuid,
                  volume_uuid=args.expect_volume_uuid, container_bytes=blocks * block_size,
                  logical=out_logical, **metadata)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
