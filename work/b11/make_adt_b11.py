#!/usr/bin/env python3
"""WP8: generate kernel.macho.adt for the X96max+ from the board DTB.

A faithful re-implementation of the contract in UniXNU's
scripts/unixnu/devicetree.py generate() (read verbatim 2026-11-30,
notes/19), restricted to the property kinds our DTS uses but keeping
upstream's conversion tables whole so nothing is silently dropped:
unknown FDT properties on exported nodes are reported on stdout.

Differences from upstream, deliberate and recorded:
- random-seed is deterministic (sha256 expansion of a fixed label)
  instead of os.urandom, so kits are reproducible byte-for-byte.
- board overrides live in BOARD below (upstream merges board.toml).
- WP13 (2026-11-30, E0054/F0045): a node carrying both #interrupt-cells
  and phandle also gets AAPL,phandle with the same value. XNU's IOKit
  registers interrupt parents only under that key
  (IODeviceTreeSupport.cpp gIODTPHandleKey); upstream's generator does
  not emit it and upstream devices never exercise the lookup (their
  interrupt-bearing nodes are status=disabled), but our enabled timer
  node crashed IODeviceTreeAlloc on exactly this gap.
"""
import hashlib
import struct
import sys
import tomllib
import zlib
from pathlib import Path

HERE = Path(__file__).parent
PROFILE = Path("/home/hatch/workspace/tvbox/src/UniXNU/profiles/os/ipados-17.7.11-21H461/profile.toml")
BOARD = {
    "adt": {"defaults": {"u32": {"sleep-disabled": 1}}},   # no suspend on this SoC (E0037)
    "payload": {"adt": {"chip_id": "0x8011", "root_match_volume_uuid": "04769D26-2CA0-4825-B443-E2E5F88300F2"}},  # A10X identity + WP12c-5 root match (notes/60)
}

# ---------- ADT node encoder (devicetree.py node()) ----------
def node(name, properties=(), children=()):
    properties = [('name', name.encode() + b'\0'), *properties]
    result = struct.pack('<II', len(properties), len(children))
    for key, data in properties:
        assert len(key.encode()) <= 31, key
        result += struct.pack('<32sI', key.encode(), len(data))
        result += data + bytes(-len(data) % 4)
    return result + b''.join(children)

# ---------- CHRP NVRAM proxy (devicetree.py empty_nvram_proxy()) ----------
def empty_nvram_proxy():
    def header(name, size):
        raw = bytearray(struct.pack('<BBH12s', 0x70, 0, size // 16, name))
        checksum = sum(raw)
        while checksum > 255:
            checksum = (checksum & 255) + (checksum >> 8)
        raw[1] = checksum
        return raw
    image = bytearray(8192)
    image[:16] = header(b'nvram', 32)
    image[32:48] = header(b'common', 16 + 2048)
    free_at = 32 + 16 + 2048
    image[free_at:free_at + 16] = header(b'free', len(image) - free_at)
    struct.pack_into('<I', image, 16, zlib.adler32(bytes(image[20:])))
    return [('nvram-bank-size', struct.pack('<I', len(image))),
            ('nvram-bank-count', struct.pack('<I', 1)),
            ('nvram-current-bank', struct.pack('<I', 0)),
            ('nvram-proxy-data', bytes(image))]

# ---------- FDT reader (devicetree.py read_fdt() semantics) ----------
class FdtNode:
    def __init__(self, name, parent=None):
        self.name, self.parent = name, parent
        self.properties, self.children = {}, []
    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()
    def strings(self, key):
        raw = self.properties.get(key, b'')
        return [v.decode() for v in raw.rstrip(b'\0').split(b'\0')] if raw else []
    def cells(self, key):
        raw = self.properties.get(key, b'')
        assert len(raw) % 4 == 0, f'{self.name}: {key} not cell aligned'
        return list(struct.unpack(f'>{len(raw)//4}I', raw)) if raw else []
    def scalar(self, key, default=None):
        values = self.cells(key)
        if not values and default is not None:
            return default
        assert len(values) == 1, f'{self.name}: {key} needs one cell'
        return values[0]
    def enabled(self):
        return self.strings('status') in ([], ['okay'], ['ok']) and (self.parent is None or self.parent.enabled())

def read_fdt(blob):
    magic, total, structure, strings_off, _, version, _, _, string_bytes, structure_bytes = struct.unpack_from('>10I', blob)
    assert magic == 0xd00dfeed and version == 17
    stack, root = [], None
    cursor, limit = structure, structure + structure_bytes
    while cursor + 4 <= limit:
        tag, = struct.unpack_from('>I', blob, cursor); cursor += 4
        if tag == 1:
            end = blob.index(b'\0', cursor, limit)
            entry = FdtNode(blob[cursor:end].decode(), stack[-1] if stack else None)
            if stack: stack[-1].children.append(entry)
            else: root = entry
            stack.append(entry); cursor = (end + 4) & ~3
        elif tag == 2:
            stack.pop()
        elif tag == 3:
            length, offset = struct.unpack_from('>II', blob, cursor); cursor += 8
            end = blob.index(b'\0', strings_off + offset, strings_off + string_bytes)
            name = blob[strings_off + offset:end].decode()
            stack[-1].properties[name] = blob[cursor:cursor + length]
            cursor = (cursor + length + 3) & ~3
        elif tag == 9:
            return root
        elif tag != 4:
            raise ValueError(f'FDT token {tag}')
    raise ValueError('FDT end token missing')

def number(cells):
    v = 0
    for c in cells: v = (v << 32) | c
    return v

def cell_count(bus, key, default):
    n = bus.scalar(key, default)
    assert n in (0, 1, 2), f'{bus.name}: {key}={n}'
    return n

def registers(entry):
    bus = entry.parent
    ac, sc = cell_count(bus, '#address-cells', 2), cell_count(bus, '#size-cells', 1)
    stride = ac + sc
    cells = entry.cells('reg')
    assert stride and len(cells) % stride == 0, f'{entry.name}: bad reg'
    return [(number(cells[i:i+ac]), number(cells[i+ac:i+stride])) for i in range(0, len(cells), stride)]

def physical(bus, address, size):
    while bus.parent is not None:
        assert 'ranges' in bus.properties, f'{bus.name}: ranges required'
        cells = bus.cells('ranges')
        if cells:
            cn = cell_count(bus, '#address-cells', 2); pn = cell_count(bus.parent, '#address-cells', 2); sn = cell_count(bus, '#size-cells', 1)
            width = cn + pn + sn
            matches = []
            for i in range(0, len(cells), width):
                child = number(cells[i:i+cn]); parent = number(cells[i+cn:i+cn+pn]); length = number(cells[i+cn+pn:i+width])
                if child <= address and address + size <= child + length:
                    matches.append(parent + address - child)
            assert len(matches) == 1, f'{bus.name}: translation count {len(matches)}'
            address = matches[0]
        bus = bus.parent
    return address

ARM_IO_ALIGN = 1 << 24
def arm_io_window(hardware):
    spans = [(physical(e.parent, a, s), s) for e in hardware if 'reg' in e.properties for a, s in registers(e)]
    if not spans: return ARM_IO_ALIGN, ARM_IO_ALIGN
    base = min(a for a, _ in spans) & ~(ARM_IO_ALIGN - 1)
    top = -(-max(a + s for a, s in spans) // ARM_IO_ALIGN) * ARM_IO_ALIGN
    assert base, 'arm-io base must be non-zero'
    return base, top - base

STRINGS = {'compatible', 'device_type', 'reg-names', 'interrupt-names', 'clock-names', 'method'}
U32 = {'phandle', 'linux,phandle', '#interrupt-cells', '#iommu-cells', '#clock-cells', 'clock-frequency', 'timebase-frequency', 'transport-encoding', 'transport-speed'}
U64 = {'redistributor-stride'}
FLAGS = {'interrupt-controller', 'dma-coherent'}
REFERENCES = {'interrupt-parent': None, 'iommus': '#iommu-cells', 'clocks': '#clock-cells'}

def hardware_properties(entry, handles, base=0, dropped=None):
    properties = []
    for key, raw in entry.properties.items():
        if key in STRINGS:
            properties.append((key, raw))
        elif key in U32:
            properties.append((key, struct.pack('<I', entry.scalar(key))))
        elif key in U64:
            cells = entry.cells(key); assert len(cells) in (1, 2)
            properties.append((key, struct.pack('<Q', number(cells))))
        elif key in FLAGS:
            assert not raw; properties.append((key, b''))
        elif key in REFERENCES:
            cells, index = entry.cells(key), 0
            while index < len(cells):
                target = handles.get(cells[index])
                assert target is not None and target.enabled(), f'{entry.name}: unresolved {key}'
                count = target.scalar(REFERENCES[key]) if REFERENCES[key] else 0
                index += count + 1
            assert index == len(cells) and cells
            properties.append((key, struct.pack(f'<{len(cells)}I', *cells)))
        elif key == 'interrupts':
            provider = entry
            while provider and 'interrupt-parent' not in provider.properties:
                provider = provider.parent
            handle = provider.scalar('interrupt-parent') if provider else None
            controller = handles.get(handle)
            cells = entry.cells(key)
            width = controller.scalar('#interrupt-cells') if controller else 0
            assert width and len(cells) % width == 0, f'{entry.name}: bad interrupts'
            properties.append((key, struct.pack(f'<{len(cells)}I', *cells)))
            if 'interrupt-parent' not in entry.properties:
                properties.append(('interrupt-parent', struct.pack('<I', handle)))
        elif key == 'reg':
            pairs = [(physical(entry.parent, a, s) - base, s) for a, s in registers(entry)]
            properties.append((key, b''.join(struct.pack('<QQ', *p) for p in pairs)))
        elif key in ('unixnu,adt-name', 'name', 'status', '#address-cells', '#size-cells'):
            pass  # consumed elsewhere / structural, upstream drops these on export too
        elif dropped is not None:
            dropped.append(f'{entry.name}: {key}')
    # WP13: mirror the phandle under the key XNU's AddPHandle reads.
    keys = {k for k, _ in properties}
    if '#interrupt-cells' in keys and 'phandle' in keys:
        value = next(v for k, v in properties if k == 'phandle')
        properties.append(('AAPL,phandle', value))
    return properties

PROPERTY_TYPES = ('string', 'strings', 'u32', 'u64', 'bytes')
def typed_properties(table):
    result = []
    for kind, properties in table.items():
        assert kind in PROPERTY_TYPES, kind
        for key, value in properties.items():
            if kind == 'string': raw = value.encode() + b'\0'
            elif kind == 'strings': raw = b''.join(i.encode() + b'\0' for i in value)
            elif kind == 'bytes': raw = bytes.fromhex(value)
            else: raw = struct.pack('<I' if kind == 'u32' else '<Q', int(value, 0) if isinstance(value, str) else value)
            result.append((key, raw))
    return result

def platform_node(name, table):
    properties = typed_properties({k: v for k, v in table.items() if k in PROPERTY_TYPES})
    children = [platform_node(c, v) for c, v in table.items() if c not in PROPERTY_TYPES]
    return node(name, properties, children)

def deep_merge(dst, src):
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict): deep_merge(dst[k], v)
        else: dst[k] = v
    return dst

def deterministic_seed(n=256):
    out, counter = b'', 0
    while len(out) < n:
        out += hashlib.sha256(b'x96maxplus-adt-seed-v1:' + bytes([counter])).digest(); counter += 1
    return out[:n]

def generate(dtb_path, unique_chip_id, trust=True, data=False, packed=False):
    config = tomllib.loads(PROFILE.read_text())
    deep_merge(config, BOARD)
    root = read_fdt(Path(dtb_path).read_bytes())
    entries = list(root.walk())
    handles = {}
    for e in entries:
        if 'phandle' in e.properties:
            h = e.scalar('phandle'); assert h and h not in handles
            handles[h] = e
    payload, platform = config.get('payload', {}), config.get('adt', {})
    options = payload.get('adt', {})
    memory = [e for e in root.children if e.strings('device_type') == ['memory'] and e.enabled()]
    assert len(memory) == 1 and len(registers(memory[0])) == 1, 'need one contiguous DRAM range'
    dram_base, dram_size = registers(memory[0])[0]
    chosen = [('random-seed', deterministic_seed()), ('dram-base', struct.pack('<Q', dram_base)),
              ('dram-size', struct.pack('<Q', dram_size)), *empty_nvram_proxy()]
    seed = int(unique_chip_id, 16); chip = int(str(options['chip_id']), 16)
    assert 0 < seed < 1 << 64 and 0 < chip < 1 << 32
    chosen += [('unique-chip-id', struct.pack('<Q', seed)), ('chip-id', struct.pack('<I', chip))]
    # Upstream devicetree.py:355-358, verbatim in shape: /chosen/root-matching
    # makes IOKitBSDInit match the root volume's IOMedia by UUID.
    if options.get('root_match_volume_uuid'):
        import uuid as _uuid
        volume = str(_uuid.UUID(options['root_match_volume_uuid'])).upper()
        chosen.append(('root-matching', ('<dict><key>IOProviderClass</key><string>IOMedia</string>'
                       '<key>IOPropertyMatch</key><dict><key>UUID</key><string>' + volume + '</string></dict></dict>\0').encode()))
    if payload.get('text_fixups'):
        chosen.append(('text-fixups', b''.join(v.encode() + b'\0' for v in payload['text_fixups'])))
    chosen_table = platform.get('chosen', {})
    chosen += typed_properties({k: v for k, v in chosen_table.items() if k in PROPERTY_TYPES})
    chosen_children = [platform_node(c, v) for c, v in chosen_table.items() if c not in PROPERTY_TYPES]
    mappings = ([('PackedRAMDisk' if packed else 'RAMDisk', bytes(16))] if data else []) + ([('TrustCache', bytes(16))] if trust else [])
    children = [node('chosen', chosen, [node('memory-map', mappings), node('manifest-properties'), *chosen_children])]
    cpus = next(e for e in root.children if e.name == 'cpus')
    cpu_nodes = []
    for e in cpus.children:
        if not e.enabled(): continue
        values = registers(e)
        assert len(values) == 1 and values[0][0] <= 0xffffffff
        props = [('reg', struct.pack('<I', values[0][0])),
                 ('state', b'running\0' if not cpu_nodes else b'waiting\0'),
                 ('device_type', b'cpu\0'), ('compatible', e.properties['compatible']),
                 ('timebase-frequency', struct.pack('<I', cpus.scalar('timebase-frequency')))]
        cpu_nodes.append(node(f'cpu{len(cpu_nodes)}', props))
    assert cpu_nodes
    children.append(node('cpus', children=cpu_nodes))
    psci = next((e for e in root.children if e.name == 'psci'), None)
    dropped = []
    if len(cpu_nodes) > 1:
        assert psci is not None and psci.strings('method') in (['smc'], ['hvc'])
        children.append(node('psci', hardware_properties(psci, handles, dropped=dropped)))
    hardware = [e for e in entries if 'unixnu,adt-name' in e.properties and e.enabled()]
    names = [e.strings('unixnu,adt-name')[0] for e in hardware]
    assert len(set(names)) == len(names)
    base, size = arm_io_window(hardware)
    children.append(node('arm-io', [('device_type', b'arm-io\0'), ('#address-cells', struct.pack('<I', 2)),
                                    ('#size-cells', struct.pack('<I', 2)), ('ranges', struct.pack('<QQQ', 0, base, size))],
                         [node(n, hardware_properties(e, handles, base, dropped)) for n, e in zip(names, hardware)]))
    for nm in ('defaults', 'options', 'product', 'buttons'):
        if nm in platform or nm in ('defaults', 'options', 'product'):
            children.append(platform_node(nm, platform.get(nm, {})))
    configured = dict(typed_properties(platform.get('root', {})))
    compatible = configured.pop('compatible', b'') + root.properties['compatible']
    root_properties = [('compatible', compatible), ('#address-cells', struct.pack('<I', 2)),
                       ('#size-cells', struct.pack('<I', 2)), *configured.items()]
    if not any(k == 'model' for k, _ in root_properties):
        root_properties.append(('model', root.properties['model']))
    if dropped: print('dropped FDT properties on export:', dropped)
    print(f'arm-io window: base {base:#x} size {size:#x}; dram {dram_base:#x}+{dram_size:#x}')
    return node('device-tree', root_properties, children)

if __name__ == '__main__':
    dtb = sys.argv[1] if len(sys.argv) > 1 else str(HERE / 'hardware.dtb')
    out = sys.argv[2] if len(sys.argv) > 2 else str(HERE / 'kernel.macho.adt')
    uid = (HERE / 'unique-chip-id.txt').read_text().strip()
    blob = generate(dtb, uid, trust=True, data=True, packed=(len(sys.argv) > 3 and sys.argv[3] == 'packed'))
    Path(out).write_bytes(blob)
    import hashlib as h
    print(f'{out}: {len(blob)} B sha256 {h.sha256(blob).hexdigest()}')
