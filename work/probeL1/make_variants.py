#!/usr/bin/env python3
"""Derive clang-crash bisect variants of MesonMmc.cpp (round 11b).

Cuts are mechanical, from the v1 file's own section layout:
  L1-43 header/includes, L44-363 anon namespace (config/registers/
  globals/host), L364-582 layout, L585-761 block class,
  L763-774 root class decl, L776-821 publication namespace,
  L823-967 root methods. Glue code is written here, not cut.
"""
from pathlib import Path

SRC = Path.home() / "workspace/X96max+-transplant-appletv/src/MesonMmc-x96maxplus/MesonMmc.cpp"
OUT = Path(__file__).resolve().parent / "variants"
lines = SRC.read_text().splitlines(keepends=True)


def rng(a: int, b: int) -> str:  # 1-based inclusive
    return "".join(lines[a - 1:b])


HEADER = rng(1, 43)
HOST_NS = rng(44, 363)  # ends right before the Layout comment; namespace still open
BLOCK = rng(585, 761)

ROOT_CLASS = """
// ---- Root service (bisect variant) ------------------------------------------
class MesonMmc : public IOService {
  OSDeclareDefaultStructors(MesonMmc)
  OSSharedPtr<IOMemoryMap> fBaseMap;
  uintptr_t fBase = 0;
public:
  bool start(IOService *provider) override;
  void stop(IOService *provider) override;
};

OSDefineMetaClassAndStructors(MesonMmc, IOService)

void MesonMmc::stop(IOService *provider)
{
  IOService::stop(provider);
}
"""

V_C_TAIL = ROOT_CLASS + """
bool MesonMmc::start(IOService *provider)
{
  if (!IOService::start(provider)) {
    return false;
  }
  IOLog("MMC-DIAG: minimal variant start\\n");
  return true;
}
"""

V_B_TAIL = ROOT_CLASS + """
bool MesonMmc::start(IOService *provider)
{
  if (!IOService::start(provider)) {
    return false;
  }
  unsigned mode = 0;
  PE_parse_boot_argn("meson-mmc", &mode, sizeof(mode));
  if (!mode) {
    return true;
  }
  fBase = mapPhys(kRegBase, kRegSize, fBaseMap);
  if (!fBase) {
    IOLog("MMC-DIAG: register map failed\\n");
    return false;
  }
  gControllerBase = fBase;
  IOLog("MMC-DIAG: snapshot clock=0x%x cfg=0x%x status=0x%x irqen=0x%x\\n",
        read32(fBase, SD_EMMC_CLOCK), read32(fBase, SD_EMMC_CFG),
        read32(fBase, SD_EMMC_STATUS), read32(fBase, SD_EMMC_IRQ_EN));
  gDmaDesc = IOBufferMemoryDescriptor::inTaskWithPhysicalMask(
      kernel_task,
      static_cast<IOOptionBits>(kIODirectionInOut) |
          static_cast<IOOptionBits>(kIOMemoryPhysicallyContiguous),
      kDmaBytes, 0xffffffffULL);
  if (!gDmaDesc || gDmaDesc->prepare(kIODirectionInOut) != kIOReturnSuccess) {
    IOLog("MMC-DIAG: DMA bounce allocation failed\\n");
    return false;
  }
  IOByteCount segLen = 0;
  gDmaPhys = gDmaDesc->getPhysicalSegment(0, &segLen, kIOMemoryMapperNone);
  gDmaVirt = static_cast<uint8_t *>(gDmaDesc->getBytesNoCopy());
  gDmaDesc->complete(kIODirectionInOut);
  if (!gDmaVirt || !gDmaPhys || segLen < kDmaBytes) {
    IOLog("MMC-DIAG: DMA bounce unusable\\n");
    return false;
  }
  gControllerLock = IOLockAlloc();
  if (!initCard()) {
    IOLog("MMC-DIAG: card init failed\\n");
    return false;
  }
  uint8_t block[kBlockSize];
  if (readBlocks(0, 1, block)) {
    IOLog("MMC-DIAG: LBA0 fnv1a64=0x%llx sig510=%02x%02x\\n",
          (unsigned long long)fnv1a64(block, kBlockSize), block[510], block[511]);
  }
  return true;
}
"""

PUBLISH_NS = """
namespace {

MesonMmcBlock *gPendingDevice[1];
IOService *gPendingProvider;

void publishThread(void *, wait_result_t)
{
  if (!gPendingDevice[0]->start(gPendingProvider)) {
    IOLog("MMC-DIAG: dummy window start failed\\n");
  }
  gPendingProvider->release();
}

} // namespace
"""

V_E_EXTRA = """
bool MesonMmc::start(IOService *provider)
{
  if (!IOService::start(provider)) {
    return false;
  }
  unsigned mode = 0;
  PE_parse_boot_argn("meson-mmc", &mode, sizeof(mode));
  if (!mode) {
    return true;
  }
  fBase = mapPhys(kRegBase, kRegSize, fBaseMap);
  if (!fBase) {
    IOLog("MMC-DIAG: register map failed\\n");
    return false;
  }
  gControllerBase = fBase;
  gDmaDesc = IOBufferMemoryDescriptor::inTaskWithPhysicalMask(
      kernel_task,
      static_cast<IOOptionBits>(kIODirectionInOut) |
          static_cast<IOOptionBits>(kIOMemoryPhysicallyContiguous),
      kDmaBytes, 0xffffffffULL);
  if (!gDmaDesc || gDmaDesc->prepare(kIODirectionInOut) != kIOReturnSuccess) {
    IOLog("MMC-DIAG: DMA bounce allocation failed\\n");
    return false;
  }
  IOByteCount segLen = 0;
  gDmaPhys = gDmaDesc->getPhysicalSegment(0, &segLen, kIOMemoryMapperNone);
  gDmaVirt = static_cast<uint8_t *>(gDmaDesc->getBytesNoCopy());
  gDmaDesc->complete(kIODirectionInOut);
  if (!gDmaVirt || !gDmaPhys || segLen < kDmaBytes) {
    IOLog("MMC-DIAG: DMA bounce unusable\\n");
    return false;
  }
  gControllerLock = IOLockAlloc();
  if (!initCard()) {
    IOLog("MMC-DIAG: card init failed\\n");
    return false;
  }
  MesonMmcBlock *device = OSTypeAlloc(MesonMmcBlock);
  if (!device || !device->init(static_cast<OSDictionary *>(nullptr)) ||
      !device->configure("OS", 2048, 1048576) || !device->attach(this)) {
    IOLog("MMC-DIAG: dummy window configure failed\\n");
    return false;
  }
  gPendingDevice[0] = device;
  gPendingProvider = this;
  retain();
  thread_t thread = nullptr;
  if (kernel_thread_start(publishThread, this, &thread) != KERN_SUCCESS) {
    release();
    return false;
  }
  thread_deallocate(thread);
  return true;
}
"""


def balance(text: str) -> int:
    return text.count("{") - text.count("}")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    full = "".join(lines)
    vd = full.replace("#include <IOKit/IODeviceMemory.h>\n", "")
    assert vd != full
    variants = {
        "VD": vd,
        "VC": HEADER + V_C_TAIL,
        "VB": HEADER + HOST_NS + "} // namespace\n" + V_B_TAIL,
        "VE": HEADER + HOST_NS + "} // namespace\n" + BLOCK + ROOT_CLASS +
              PUBLISH_NS + V_E_EXTRA,
    }
    for name, text in variants.items():
        path = OUT / f"MesonMmc-{name}.cpp"
        path.write_text(text)
        print(name, len(text), "bytes, brace balance", balance(text),
              "MMC-DIAG lines", text.count("MMC-DIAG"))


if __name__ == "__main__":
    main()
