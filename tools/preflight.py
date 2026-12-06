#!/usr/bin/env python3
"""Pre-flight checklist for one card image: every item prints PASS or FAIL.

Budget so far was wasted on boots that could never have worked (missing loader, wrong ADT keys,
stale trust cache). This inspects the image itself, the payload inside it and the write script
before anything touches the card, so a failure is found offline in seconds instead of after a
four-minute boot cycle.

Usage: preflight.py <card image> [--expect-kernel SHA] [--write-script PATH]
"""
import hashlib
import importlib.util
import json
import re
import struct
import sys
from pathlib import Path

WP9 = Path('/mnt/d/caogao/wp9')
PAYLOAD_ON_DISK = Path('/root/unixnu-build/UniXNU/out/x96maxplus/tvos-17.6.1-21M80/x96maxplus/payload')
REQUIRED_ARGS = ('debug=0x14e', 'serial=3', 'meson-mmc=3', 'meson-mmc-root=1',
                 'armcpu-quiesce-keep=1', 'pmgr=2', 'panic_on_crash_disabled=1',
                 'amfi_get_out_of_my_way=1', '-apfs_shared_datavolume')
FORBIDDEN_ARGS = ('cs_enforcement_disable', 'kextlog=')
LOADER_SHA = 'd8475353cc506a0a22b06e52f9b0f4ddb549fa82e9184e9147e4faa1f5b2401a'
ADT_FORBIDDEN = (b'darwinboot-memory-size', b'darwinboot-loader-inputs')
# docs/concepts/payload: DarwinBoot returns EFI_COMPROMISED_DATA unless every input it copies has
# a placeholder in the ADT, and it falls back to a 256 MiB contiguous window otherwise.
ADT_PLACEHOLDERS = (b'memory-map', b'TrustCache')
WINDOW_DEFAULT = 256 * 1024 * 1024
ARG_PATTERN = re.compile(r'^[A-Za-z0-9_.\-]+(=[A-Za-z0-9_.,\-]+)?$')
ARGS_LIMIT = 1000
HEAD_PREFIX = 126877696

spec = importlib.util.spec_from_file_location('mb', str(WP9 / 'make_b55_head.py'))
mb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mb)

results = []


def check(name, ok, detail=''):
    results.append((ok, name, detail))
    print('%s  %-52s %s' % ('PASS' if ok else 'FAIL', name, detail))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_trust(bundle):
    """Apply docs/concepts/payload's trust-cache package rules; return a problem string or None."""
    if len(bundle) < 8:
        return 'package shorter than its header'
    count = struct.unpack_from('<I', bundle, 0)[0]
    if not 1 <= count <= 128:
        return 'cache count %d outside 1..128' % count
    if len(bundle) < 4 + 4 * count:
        return 'offset table truncated'
    offsets = [struct.unpack_from('<I', bundle, 4 + 4 * i)[0] for i in range(count)]
    if offsets != sorted(offsets):
        return 'offset table is not ascending'
    for index, offset in enumerate(offsets):
        end = offsets[index + 1] if index + 1 < len(offsets) else len(bundle)
        if not 0 < offset < end <= len(bundle):
            return 'cache %d spans %d..%d of %d' % (index, offset, end, len(bundle))
        module = bundle[offset:end]
        version = struct.unpack_from('<I', module, 0)[0]
        if version != 2:
            return 'cache %d starts with version %d, need 2' % (index, version)
        entries = struct.unpack_from('<I', module, 20)[0] if len(module) >= 24 else 0
        if len(module) != 24 + entries * 24:
            return 'cache %d is %d B for %d entries' % (index, len(module), entries)
        previous = b''
        for entry in range(entries):
            at = 24 + entry * 24
            digest = module[at:at + 20]
            # Entry layout read off the tvOS cache: cdhash[20], one byte hash type (1 SHA-1,
            # 2 SHA-256), one byte flags, then a u16. The documented range for the type is 1..4.
            hash_type = module[at + 20]
            if not 1 <= hash_type <= 4:
                return 'cache %d entry %d has hash type %d' % (index, entry, hash_type)
            if digest < previous:
                return 'cache %d entries are not in ascending hash order' % index
            previous = digest
    return None


def validate_packed_seed(seed, window):
    """Check the DBRDISK1 extent table; return a problem string or None."""
    if seed[:8] != b'DBRDISK1':
        return 'not a DBRDISK1 seed'
    version = struct.unpack_from('<I', seed, 8)[0]
    if version != 1:
        return 'seed version %d, expected 1' % version
    page = struct.unpack_from('<I', seed, 12)[0]
    expanded = struct.unpack_from('<Q', seed, 16)[0]
    count = struct.unpack_from('<I', seed, 24)[0]
    if not page or page & (page - 1):
        return 'page size %d is not a power of two' % page
    if not 1 <= count <= 4096:
        return 'extent count %d outside 1..4096' % count
    if len(seed) < 32 + count * 16:
        return 'extent table truncated (%d entries in %d bytes)' % (count, len(seed))
    total = 0
    previous_end = 0
    for index in range(count):
        offset, length = struct.unpack_from('<QQ', seed, 32 + index * 16)
        if offset % page or length % page:
            return 'extent %d is not page aligned' % index
        if offset < previous_end:
            return 'extent %d overlaps the previous one' % index
        if offset + length > expanded:
            return 'extent %d runs past the expanded size' % index
        previous_end = offset + length
        total += length
    if total > window:
        return 'extents total %d B, window is %d' % (total, window)
    return None


def fat16_geometry(payload):
    """Report the FAT geometry the payload volume declares, and whether it is a sane FAT16."""
    bytes_per_sector = struct.unpack_from('<H', payload, 0x0B)[0]
    per_cluster = payload[0x0D]
    reserved = struct.unpack_from('<H', payload, 0x0E)[0]
    total = struct.unpack_from('<I', payload, 0x20)[0] or struct.unpack_from('<H', payload, 0x13)[0]
    fat16 = struct.unpack_from('<H', payload, 0x16)[0]
    clusters = total // per_cluster if per_cluster else 0
    return dict(bytes_per_sector=bytes_per_sector, per_cluster=per_cluster, total=total,
                fat16=fat16, clusters=clusters)


def payload_of(head):
    p1_base = 2048 * 512
    ux_bytes, outer, ux_hit = mb.extract_file(head, p1_base, '/UXBOOT.IMG')
    ux = bytearray(ux_bytes)
    page = struct.unpack_from('<I', ux, 36)[0]
    ksize = struct.unpack_from('<I', ux, 8)[0]
    rsize = struct.unpack_from('<I', ux, 16)[0]
    offset = page + ((ksize + page - 1) // page) * page
    return ux, page, ksize, rsize, offset, bytes(ux[offset:offset + rsize])


def main():
    image = Path(sys.argv[1])
    expect_kernel = None
    write_script = None
    for index, value in enumerate(sys.argv):
        if value == '--expect-kernel':
            expect_kernel = sys.argv[index + 1]
        if value == '--write-script':
            write_script = Path(sys.argv[index + 1])

    head = bytearray(image.read_bytes())
    print('image %s  %d B  sha256 %s' % (image.name, len(head), sha(bytes(head))[:32]))
    print('prefix (first %d B) sha256 %s\n' % (HEAD_PREFIX, sha(bytes(head[:HEAD_PREFIX]))[:32]))

    # --- boot image -------------------------------------------------------
    ux, page, ksize, rsize, offset, payload = payload_of(head)
    # This boot image was built with 2048-byte pages; only the header's own value matters,
    # because the payload offset and the SHA-1 are computed from it.
    check('boot image page size is the expected 2048', page == 2048, 'page=%d' % page)
    # U-Boot relocates uxboot.img to 0x1080000 and secmon starts at 0x5000000; probe b74 showed
    # that a 71.7 MiB image makes bootm return without booting, so this bound is a hard gate.
    LOAD_LIMIT = 0x5000000 - 0x1080000
    check('boot image fits 0x1080000..0x5000000 (63.5 MiB)', len(ux) <= LOAD_LIMIT,
          '%d B, limit %d B, %d B spare' % (len(ux), LOAD_LIMIT, LOAD_LIMIT - len(ux)))
    # The ramdisk must be exactly the finished payload; its size is no longer a fixed constant
    # now that the Data seed grows the payload.
    final_record_path = PAYLOAD_ON_DISK / 'payload-final.json'
    expected_ramdisk = None
    if final_record_path.exists() and '--handmade-payload' not in sys.argv:
        expected_ramdisk = json.loads(final_record_path.read_text()).get('payload_bytes')
    check('ramdisk size equals the finished payload',
          expected_ramdisk is None or rsize == expected_ramdisk,
          'ramdisk=%d record=%s' % (rsize, expected_ramdisk))
    recomputed = hashlib.sha1()
    recomputed.update(bytes(ux[page:page + ksize]))
    recomputed.update(struct.pack('<I', ksize))
    recomputed.update(payload)
    recomputed.update(struct.pack('<I', rsize))
    recomputed.update(b'')
    recomputed.update(struct.pack('<I', 0))
    check('boot image SHA-1 field matches its contents', bytes(ux[576:608])[:20] == recomputed.digest(),
          bytes(ux[576:608])[:20].hex()[:16])

    # --- payload contents -------------------------------------------------
    def read(path):
        data, _, _ = mb.extract_file(payload, 0, path)
        return data

    kernel = read('/EFI/UniXNU/Payloads/kernel.macho')
    check('kernel present', len(kernel) > 40_000_000, '%d B %s' % (len(kernel), sha(kernel)[:16]))
    if expect_kernel:
        check('kernel is the expected build', sha(kernel).startswith(expect_kernel),
              'want %s' % expect_kernel[:16])

    adt = read('/EFI/UniXNU/Payloads/kernel.macho.adt')
    check('ADT present', len(adt) > 8000, '%d B %s' % (len(adt), sha(adt)[:16]))

    # --- keystore wiring --------------------------------------------------
    # b91 booted a kernel that carried the prelinked AppleSEPKeyStore *and* UniXNU's AppleKeyStore
    # stand-in, and panicked before launchd: "OSMetaClass: Kext com.apple.driver.AppleSEPKeyStore
    # class AppleKeyStore is a duplicate". The two are mutually exclusive inside one image.
    has_standin = b'NativeKeyStoreEvents' in kernel
    has_sep = b'AppleSEPKeyStore' in kernel
    check('keystore: stand-in and AppleSEPKeyStore are mutually exclusive',
          not (has_standin and has_sep), 'stand-in=%d SEP=%d' % (has_standin, has_sep))

    # Symbols alone cannot catch the wiring bugs that cost boots b93-b95, so check the sources too.
    keystore_source = Path('/root/unixnu-build/UniXNU-x96maxplus/package/KeyStoreBoard.cpp')
    mmc_source = Path('/root/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp')
    if keystore_source.is_file():
        text = keystore_source.read_text()
        allocate = text.find('native_keyevents_allocate()')
        attach = text.find('->attach(', allocate) if allocate >= 0 else -1
        initialise = text.find('->init()', allocate) if allocate >= 0 else -1
        # b94/b95 data-aborted inside IORegistryEntry::attachToParent (far 0x8) because the freshly
        # allocated service was attached without init().
        check('keystore: allocated service is init()ed before attach',
              allocate >= 0 and (attach < 0 or 0 <= initialise < attach),
              'allocate=%d init=%d attach=%d' % (allocate, initialise, attach))
    if mmc_source.is_file():
        declarations = [line for line in mmc_source.read_text().splitlines()
                        if 'unixnu_keystore_register' in line and 'extern' in line]
        # A linkage specification cannot appear inside a function body: b93 failed to compile with
        # "expected unqualified-id" and b94 linked the C++-mangled name. The declaration must sit at
        # file scope, which is why it has to start in column 0.
        check('keystore: weak declaration is at file scope',
              all(not line.startswith((' ', '\t')) for line in declarations),
              '%d declaration(s)' % len(declarations))

    # The node may come from the ADT or be created by the kernel at boot (tvos-dt-fstab.patch);
    # either satisfies mount-phase-1, so the check follows whichever this image uses.
    kernel_builds_fstab = b'created /filesystems/fstab' in kernel
    check('fstab node is provided by the ADT or the kernel',
          (b'filesystems' in adt and b'fstab' in adt) or kernel_builds_fstab,
          'kernel creates it' if kernel_builds_fstab else 'ADT declares it')
    absent = [name.decode() for name in ADT_FORBIDDEN if name in adt]
    check('ADT omits the refused memory window keys', not absent, ','.join(absent) or 'none')
    missing_placeholders = [name.decode() for name in ADT_PLACEHOLDERS if name not in adt]
    check('ADT carries the DarwinBoot input placeholders', not missing_placeholders,
          ','.join(missing_placeholders) or 'memory-map,TrustCache')
    check('ADT carries root-matching', b'root-matching' in adt, '06945799 present=%s' % (b'06945799' in adt))
    check('ADT carries the /product identity', b'product-name' in adt, 'AppleTV6,2=%s' % (b'AppleTV6,2' in adt))

    trust = read('/EFI/UniXNU/Payloads/kernel.macho.trustcache')
    bundle = (WP9 / 'tvos-trust/ipsw-trust.bundle').read_bytes()
    check('trust cache is the tvOS bundle', trust == bundle, '%d B %s' % (len(trust), sha(trust)[:16]))
    problem = validate_trust(trust)
    check('trust cache satisfies the DarwinBoot package rules', problem is None, problem or 'valid')

    loader = read('/EFI/UniXNU/Payloads/DarwinBoot.efi')
    check('payload loader is the known-good DarwinBoot', sha(loader) == LOADER_SHA,
          '%d B %s' % (len(loader), sha(loader)[:16]))

    # The hand-assembled payload names the seed data.img; the pipeline names it scratch-data.img.
    seed = None
    for candidate in ('/EFI/UniXNU/Payloads/scratch-data.img', '/EFI/UniXNU/Payloads/data.img'):
        try:
            seed = read(candidate)
            break
        except (Exception, SystemExit):
            # extract_file reports a missing path with SystemExit, not an exception.
            continue
    check('Data seed present', seed is not None and len(seed) > 100_000,
          '%d B %s' % (len(seed), sha(seed)[:16]) if seed else 'missing')
    packed = seed[:8] == b'DBRDISK1'
    declared = b'PackedRAMDisk' in adt
    # Probe b66: a packed seed against the dense placeholder made DarwinBoot read the extent
    # header's 8 GiB expanded size as the ramdisk size and refuse the boot. A *dense* seed with
    # the r40 ADT does boot (probe b69) because the kernel's RAM block driver treats the initrd
    # as the volume's initial content and grows it, so only the packed case must match exactly.
    check('seed form matches the ADT placeholder',
          (not packed) or declared,
          'seed=%s adt=%s' % ('packed' if packed else 'dense', 'PackedRAMDisk' if declared else 'RAMDisk'))
    if packed:
        # docs/concepts/payload: the packed seed is DBRDISK1, a version, a page size, the expanded
        # size and an (offset, length) extent table. Only the extents are copied, so the window
        # has to hold the extents -- not the expanded size, which is sparse RAM.
        problem = validate_packed_seed(seed, WINDOW_DEFAULT)
        check('packed seed extents fit the default window', problem is None, problem or 'valid')

    toml = read('/EFI/UniXNU/unixnu.toml').decode('utf-8')
    check('config declares the payload loader driver', 'Payloads/DarwinBoot.efi' in toml, '')
    default = re.search(r'default = "([^"]+)"', toml)
    entry_ids = re.findall(r'id = "([^"]+)"', toml)
    xnu_entries = re.findall(r'id = "([^"]+)"\s*\n\s*title = "[^"]*"\s*\n\s*type = "xnu"', toml)
    check('config default names an existing entry',
          default is not None and default.group(1) in entry_ids,
          default.group(1) if default else 'missing')
    check('config default entry is an xnu entry',
          default is not None and default.group(1) in xnu_entries,
          default.group(1) if default else 'missing')
    check('config entry points at the kernel', 'path = "Payloads/kernel.macho"' in toml, '')
    check('config entry points at the data seed',
          'initrd = "Payloads/scratch-data.img"' in toml or 'initrd = "Payloads/data.img"' in toml, '')
    line = next((l for l in toml.splitlines() if l.startswith('args')), '')
    missing = [flag for flag in REQUIRED_ARGS if flag not in line]
    check('command line carries every required flag', not missing, ','.join(missing) or 'all present')
    bad = [flag for flag in FORBIDDEN_ARGS if flag in line]
    check('command line carries no forbidden flag', not bad, ','.join(bad) or 'none')
    merged = line.split('=', 1)[1].strip().strip('"') if '=' in line else ''
    check('command line fits the 1000-byte limit', len(merged) <= ARGS_LIMIT,
          '%d bytes' % len(merged))
    malformed = [token for token in merged.split() if not ARG_PATTERN.match(token)]
    check('every argument matches the documented pattern', not malformed,
          ','.join(malformed) or 'all valid')

    # --- volume and window ------------------------------------------------
    geometry = fat16_geometry(payload)
    check('payload volume is FAT16 (DarwinBoot mis-sizes forced FAT32)',
          geometry['fat16'] != 0 and 4085 <= geometry['clusters'] <= 65525,
          'fat16=%d clusters=%d spc=%d' % (geometry['fat16'], geometry['clusters'], geometry['per_cluster']))
    content = len(kernel) + len(adt) + len(trust) + len(loader) + len(seed) + len(toml)
    check('payload files fit the volume', content <= rsize, '%d of %d B' % (content, rsize))
    needed = len(kernel) + len(payload)
    check('kernel and ramdisk fit the default 256 MiB window', needed <= WINDOW_DEFAULT,
          '%d of %d B' % (needed, WINDOW_DEFAULT))

    # --- pipeline agreement ----------------------------------------------
    report = PAYLOAD_ON_DISK / 'payload.json'
    final = PAYLOAD_ON_DISK / 'payload-final.json'
    if report.exists() and '--handmade-payload' not in sys.argv:
        recorded = json.loads(report.read_text())
        check('pipeline report names this kernel', recorded.get('kernel_sha256') == sha(kernel),
              recorded.get('kernel_sha256', '')[:16])
    if final.exists() and '--handmade-payload' not in sys.argv:
        # The pipeline report is written before the loader is added, so the finished payload is
        # recorded separately; that record is what the card must match. A hand-assembled card
        # (--handmade-payload) keeps the known-good payload and only swaps files, so it has no
        # record to compare against.
        finished = json.loads(final.read_text())
        check('payload matches the finished payload record',
              finished.get('payload_sha256') == sha(payload),
              finished.get('payload_sha256', '')[:16])
        check('finished payload carries the recorded loader',
              finished.get('loader_sha256') == sha(loader),
              finished.get('loader_sha256', '')[:16])

    # --- the write script -------------------------------------------------
    if write_script:
        text = write_script.read_text()
        full = re.search(r"\$headSha\s*=\s*'([0-9a-f]{64})'", text)
        prefix = re.search(r"\$headPrefixSha\s*=\s*'([0-9a-f]{64})'", text)
        target = re.search(r"\$head\s*=\s*'([^']+)'", text)
        # The script is a PowerShell file, so its path uses backslashes.
        named = target.group(1).replace('\\', '/').split('/')[-1] if target else 'missing'
        check('write script points at this image', named == image.name, named)
        check('write script full digest matches', full is not None and full.group(1) == sha(bytes(head)),
              full.group(1)[:16] if full else 'missing')
        check('write script prefix digest matches',
              prefix is not None and prefix.group(1) == sha(bytes(head[:HEAD_PREFIX])),
              prefix.group(1)[:16] if prefix else 'missing')

    failed = [name for ok, name, _ in results if not ok]
    print('\n%d checks, %d failed' % (len(results), len(failed)))
    if failed:
        for name in failed:
            print('  FAILED: %s' % name)
        return 1
    print('READY: the image is consistent with the pipeline and the write script.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
