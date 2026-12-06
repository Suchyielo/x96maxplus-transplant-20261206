// SPDX-License-Identifier: BSD-2-Clause-Patent
// MesonMmc: native XNU block storage for the Amlogic SM1 (S905X3)
// SD_EMMC host controller, x96maxplus TF (SD) slot first.
//
// Structure follows the ecosystem's proven native transports
// (NativeEmmc / ShengUfs): a polled host layer over the mapped
// register block, a GPT + SHNGROOT layout reader, and one
// IOBlockStorageDevice per published root window (SystemOS first,
// OS last). The host transfer model follows U-Boot's meson_gx_mmc
// driver verbatim: single-descriptor DMA straight to memory via
// CMD_DAT, CMD_CFG/CMD_ARG composition, STATUS polling. Register
// numbers and bit fields are from U-Boot's meson_gx_mmc.h (kept in
// the transplant project's work/wp12c/refs/ with the sources read).
//
// Deliberately read-only: no write command is ever issued.
// Behaviour is gated by boot arguments, mirroring NativeEmmc:
//   meson-mmc=1  passive probe: snapshot + one CMD17 at the state
//                the bootloader left behind; log only.
//   meson-mmc=2  full card init + layout parse; log only.
//   meson-mmc=3  root mode: init, parse, publish the windows.
// Diagnostics are IOLog lines prefixed "MMC-DIAG:".
#include <IOKit/IOService.h>
#include <IOKit/IODeviceMemory.h>
#include <IOKit/IOPlatformExpert.h>
#include <IOKit/IOLib.h>
#include <IOKit/IOMemoryDescriptor.h>
#include <IOKit/IOBufferMemoryDescriptor.h>
#include <IOKit/IOBSD.h>
#include <IOKit/storage/IOBlockStorageDevice.h>
#include <IOKit/storage/IOStorageDeviceCharacteristics.h>
#include <sys/param.h>
#include <sys/types.h>
#include <libkern/c++/OSDictionary.h>
#include <libkern/c++/OSIterator.h>
#include <libkern/c++/OSNumber.h>
#include <libkern/c++/OSString.h>
#include <libkern/libkern.h>
#include <libkern/crypto/sha2.h>
#include <kern/thread.h>
#include <kern/clock.h>
#include <pexpert/pexpert.h>
#include <kern/debug.h>

namespace {

// ---- Configuration (transplant notes/47 section 5) ------------------------
#ifndef CONFIG_XNU_MESONMMC_REG_BASE
#define CONFIG_XNU_MESONMMC_REG_BASE 0xFFE05000ULL // sd_emmc_b, TF slot
#endif
#ifndef CONFIG_XNU_MESONMMC_F_MAX_HZ
#define CONFIG_XNU_MESONMMC_F_MAX_HZ 24000000U
#endif
constexpr uint64_t kRegBase = CONFIG_XNU_MESONMMC_REG_BASE;
constexpr uint64_t kRegSize = 0x800;
constexpr uint32_t kBlockSize = 512;
constexpr uint32_t kChunkBlocks = 128; // 64 KiB per host transfer
constexpr uint32_t kDmaBlocks = 512;   // 256 KiB bounce, < 4 GiB phys
constexpr uint32_t kDmaBytes = kDmaBlocks * kBlockSize;

// ---- SD_EMMC registers (U-Boot meson_gx_mmc.h) ----------------------------
constexpr uint32_t SD_EMMC_CLOCK = 0x00;
constexpr uint32_t SD_EMMC_CFG = 0x44;
constexpr uint32_t SD_EMMC_STATUS = 0x48;
constexpr uint32_t SD_EMMC_IRQ_EN = 0x4c;
constexpr uint32_t SD_EMMC_CMD_CFG = 0x50;
constexpr uint32_t SD_EMMC_CMD_ARG = 0x54;
constexpr uint32_t SD_EMMC_CMD_DAT = 0x58;
constexpr uint32_t SD_EMMC_CMD_RSP = 0x5c;
constexpr uint32_t SD_EMMC_CMD_RSP1 = 0x60;
constexpr uint32_t SD_EMMC_CMD_RSP2 = 0x64;
constexpr uint32_t SD_EMMC_CMD_RSP3 = 0x68;

constexpr uint32_t CLK_SRC_24M = 0u << 6;
constexpr uint32_t CLK_CO_PHASE_270 = 3u << 8; // SM1: U-Boot notes 180 is unstable > 50 MHz
constexpr uint32_t CLK_TX_PHASE_000 = 0u << 10;

constexpr uint32_t CFG_BUS_WIDTH_MASK = 3u << 0;
constexpr uint32_t CFG_BUS_WIDTH_1 = 0u;
constexpr uint32_t CFG_BUS_WIDTH_4 = 1u;
constexpr uint32_t CFG_BL_LEN_MASK = 0xfu << 4;
constexpr uint32_t CFG_BL_LEN_512 = 9u << 4;
constexpr uint32_t CFG_RESP_TIMEOUT_256 = 8u << 8;
constexpr uint32_t CFG_RC_CC_16 = 4u << 12;
constexpr uint32_t CFG_SDCLK_ALWAYS_ON = 1u << 18;
constexpr uint32_t CFG_AUTO_CLK = 1u << 23;

constexpr uint32_t STATUS_MASK = 0xffffu;
constexpr uint32_t STATUS_ERR_MASK = 0x1fffu;
constexpr uint32_t STATUS_RESP_TIMEOUT = 1u << 11;
constexpr uint32_t STATUS_END_OF_CHAIN = 1u << 13;

constexpr uint32_t CMD_CFG_LENGTH_MASK = 0x1ffu;
constexpr uint32_t CMD_CFG_BLOCK_MODE = 1u << 9;
constexpr uint32_t CMD_CFG_R1B = 1u << 10;
constexpr uint32_t CMD_CFG_END_OF_CHAIN = 1u << 11;
constexpr uint32_t CMD_CFG_TIMEOUT_4S = 12u << 12;
constexpr uint32_t CMD_CFG_NO_RESP = 1u << 16;
constexpr uint32_t CMD_CFG_DATA_IO = 1u << 18;
constexpr uint32_t CMD_CFG_RESP_NOCRC = 1u << 20;
constexpr uint32_t CMD_CFG_RESP_128 = 1u << 21;
constexpr uint32_t CMD_CFG_OWNER = 1u << 31;

// JEDEC R1 response error bits (same mask NativeEmmc uses).
constexpr uint32_t kR1ErrorMask = 0xFDF9A080U;

// ---- Globals shared by the root service and the window devices ------------
IOLock *gControllerLock = nullptr;
uintptr_t gControllerBase = 0;
IOBufferMemoryDescriptor *gDmaDesc = nullptr;
uint8_t *gDmaVirt = nullptr;
uint64_t gDmaPhys = 0;
bool gCardReady = false;
uint64_t gCardBlocks = 0;
uint32_t gRca = 0;

inline uint32_t read32(uintptr_t base, uint32_t offset)
{
  return *reinterpret_cast<volatile uint32_t *>(base + offset);
}

inline void write32(uintptr_t base, uint32_t offset, uint32_t value)
{
  *reinterpret_cast<volatile uint32_t *>(base + offset) = value;
}

uintptr_t mapPhys(uint64_t phys, uint64_t length, OSSharedPtr<IOMemoryMap> &keep)
{
  // Same mapping helper NativeEmmc uses for its register block.
  IODeviceMemory *memory = IODeviceMemory::withRange(phys, length);
  if (!memory) {
    return 0;
  }
  keep = OSSharedPtr<IOMemoryMap>(memory->map(kIOMapAnywhere | kIOMapInhibitCache),
                                  OSNoRetain);
  memory->release();
  return keep ? static_cast<uintptr_t>(keep->getVirtualAddress()) : 0;
}

uint64_t fnv1a64(const uint8_t *data, uint64_t bytes)
{
  uint64_t hash = 0xcbf29ce484222325ULL;
  for (uint64_t i = 0; i < bytes; ++i) {
    hash ^= data[i];
    hash *= 0x100000001b3ULL;
  }
  return hash;
}

// ---- Host layer -----------------------------------------------------------
// Response kinds for the commands this driver issues.
enum RespKind { kRespNone, kRespR1, kRespR1b, kRespR2, kRespR3, kRespR6, kRespR7 };

// Issue one command. When blocks > 0 the transfer is a read of
// blocks * 512 bytes into the DMA bounce buffer (physical gDmaPhys).
// Mirrors U-Boot meson_mmc_setup_cmd/setup_addr/send_cmd.
bool sendCommand(uint32_t index, uint32_t arg, RespKind resp, uint32_t blocks,
                 uint32_t *respOut, uint32_t *statusOut)
{
  uintptr_t base = gControllerBase;
  uint32_t cmd = (index << 24) | CMD_CFG_TIMEOUT_4S | CMD_CFG_OWNER | CMD_CFG_END_OF_CHAIN;
  switch (resp) {
    case kRespNone: cmd |= CMD_CFG_NO_RESP; break;
    case kRespR2: cmd |= CMD_CFG_RESP_128; break; // R2 carries a CRC (U-Boot/Linux rule)
    case kRespR3: cmd |= CMD_CFG_RESP_NOCRC; break;
    case kRespR1b: cmd |= CMD_CFG_R1B; break;
    default: break; // R1/R6/R7: short response with CRC
  }
  uint32_t dataPhys = 0;
  if (blocks) {
    uint32_t cfg = read32(base, SD_EMMC_CFG);
    cfg = (cfg & ~CFG_BL_LEN_MASK) | CFG_BL_LEN_512;
    write32(base, SD_EMMC_CFG, cfg);
    cmd |= CMD_CFG_DATA_IO | CMD_CFG_BLOCK_MODE | (blocks & CMD_CFG_LENGTH_MASK);
    dataPhys = static_cast<uint32_t>(gDmaPhys);
  }
  write32(base, SD_EMMC_STATUS, STATUS_MASK);
  write32(base, cmd, SD_EMMC_CMD_CFG);
  write32(base, dataPhys, SD_EMMC_CMD_DAT);
  write32(base, arg, SD_EMMC_CMD_ARG);

  uint32_t status = 0;
  // Polled completion: identification commands finish in well under
  // a millisecond; data reads of 64 KiB at 400 kHz take ~1.3 s worst
  // case during probing, so allow a generous bound and report.
  for (unsigned spin = 0; spin < 400000; ++spin) {
    status = read32(base, SD_EMMC_STATUS);
    if (status & STATUS_END_OF_CHAIN) {
      break;
    }
    if ((spin & 0x3ff) == 0x3ff) {
      IODelay(10);
    }
  }
  if (statusOut) {
    *statusOut = status;
  }
  if (!(status & STATUS_END_OF_CHAIN) || (status & STATUS_RESP_TIMEOUT) ||
      (status & STATUS_ERR_MASK)) {
    write32(base, SD_EMMC_STATUS, STATUS_MASK);
    return false;
  }
  if (respOut) {
    if (resp == kRespR2) {
      respOut[0] = read32(base, SD_EMMC_CMD_RSP3);
      respOut[1] = read32(base, SD_EMMC_CMD_RSP2);
      respOut[2] = read32(base, SD_EMMC_CMD_RSP1);
      respOut[3] = read32(base, SD_EMMC_CMD_RSP);
    } else {
      respOut[0] = read32(base, SD_EMMC_CMD_RSP);
    }
  }
  write32(base, SD_EMMC_STATUS, STATUS_MASK);
  return true;
}

void setClock(uint32_t hz)
{
  uintptr_t base = gControllerBase;
  uint32_t div = (24000000U + hz - 1) / hz;
  if (div > 63) {
    div = 63;
  }
  if (div < 1) {
    div = 1;
  }
  write32(base, SD_EMMC_CLOCK, CLK_SRC_24M | CLK_CO_PHASE_270 | CLK_TX_PHASE_000 | div);
  IODelay(100);
}

void setBusWidth(uint32_t code)
{
  uintptr_t base = gControllerBase;
  uint32_t cfg = read32(base, SD_EMMC_CFG);
  cfg = (cfg & ~CFG_BUS_WIDTH_MASK) | code;
  write32(base, SD_EMMC_CFG, cfg);
}

// Read count 512-byte blocks at lba into out (host-side buffer).
// Serialized by the caller through gControllerLock.
bool readBlocks(uint64_t lba, uint32_t count, uint8_t *out)
{
  uint32_t done = 0;
  while (done < count) {
    uint32_t n = count - done;
    if (n > kChunkBlocks) {
      n = kChunkBlocks;
    }
    if (gDmaDesc->prepare(kIODirectionIn) != kIOReturnSuccess) {
      return false;
    }
    uint32_t resp = 0, status = 0;
    bool ok = sendCommand(n == 1 ? 17 : 18, static_cast<uint32_t>(lba + done),
                          kRespR1, n, &resp, &status);
    gDmaDesc->complete(kIODirectionIn);
    if (!ok || (resp & kR1ErrorMask)) {
      IOLog("MMC-DIAG: read lba=%llu n=%u failed status=0x%x resp=0x%x\n",
            lba + done, n, status, resp);
      if (n > 1) {
        // Best-effort CMD12: leave the card in transfer state.
        uint32_t r12 = 0, s12 = 0;
        sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
      }
      return false;
    }
    memcpy(out + static_cast<uint64_t>(done) * kBlockSize, gDmaVirt,
           static_cast<uint64_t>(n) * kBlockSize);
    done += n;
  }
  return true;
}

// Full SD card identification at the SD_EMMC_B host. On success
// gCardBlocks/gRca are set and the host runs 4-bit at full clock.
bool initCard()
{
  uintptr_t base = gControllerBase;
  write32(base, SD_EMMC_IRQ_EN, 0);
  write32(base, SD_EMMC_STATUS, STATUS_MASK);
  uint32_t cfg = read32(base, SD_EMMC_CFG);
  cfg = (cfg & ~CFG_SDCLK_ALWAYS_ON) | CFG_AUTO_CLK | CFG_RESP_TIMEOUT_256 |
        CFG_RC_CC_16 | CFG_BL_LEN_512;
  cfg = (cfg & ~CFG_BUS_WIDTH_MASK) | CFG_BUS_WIDTH_1;
  write32(base, SD_EMMC_CFG, cfg);
  setClock(400000);

  uint32_t resp[4] = {};
  uint32_t status = 0;
  if (!sendCommand(0, 0, kRespNone, 0, nullptr, &status)) {
    IOLog("MMC-DIAG: CMD0 failed status=0x%x\n", status);
    return false;
  }
  IODelay(1000);
  if (!sendCommand(8, 0x1aa, kRespR7, 0, resp, &status) ||
      (resp[0] & 0xff) != 0xaa) {
    IOLog("MMC-DIAG: CMD8 failed status=0x%x resp=0x%x (legacy cards unsupported)\n",
          status, resp[0]);
    return false;
  }
  // ACMD41: HCS + 3.0-3.4 V window, poll the busy bit.
  uint32_t ocr = 0;
  bool ready = false;
  for (unsigned tries = 0; tries < 200 && !ready; ++tries) {
    if (!sendCommand(55, 0, kRespR1, 0, resp, &status)) {
      IOLog("MMC-DIAG: CMD55 failed status=0x%x\n", status);
      return false;
    }
    if (!sendCommand(41, 0x40ff8000, kRespR3, 0, resp, &status)) {
      IOLog("MMC-DIAG: ACMD41 failed status=0x%x\n", status);
      return false;
    }
    ocr = resp[0];
    ready = (ocr & 0x80000000) != 0;
    if (!ready) {
      IODelay(10000);
    }
  }
  if (!ready || !(ocr & 0x40000000)) {
    IOLog("MMC-DIAG: ACMD41 not ready or not SDHC/SDXC ocr=0x%x\n", ocr);
    return false;
  }
  if (!sendCommand(2, 0, kRespR2, 0, resp, &status)) {
    IOLog("MMC-DIAG: CMD2 failed status=0x%x\n", status);
    return false;
  }
  if (!sendCommand(3, 0, kRespR6, 0, resp, &status) || (resp[0] & kR1ErrorMask)) {
    IOLog("MMC-DIAG: CMD3 failed status=0x%x resp=0x%x\n", status, resp[0]);
    return false;
  }
  gRca = resp[0] >> 16;
  // CSD: capacity from the v2 layout (C_SIZE at bits [69:48]).
  if (!sendCommand(9, gRca << 16, kRespR2, 0, resp, &status)) {
    IOLog("MMC-DIAG: CMD9 failed status=0x%x\n", status);
    return false;
  }
  uint32_t csdStructure = (resp[0] >> 30) & 0x3; // RSP3 holds CSD bits [127:96]
  uint32_t cSize = ((resp[1] & 0x3f) << 16) | ((resp[2] >> 16) & 0xffff);
  if (csdStructure != 1) {
    IOLog("MMC-DIAG: CSD structure %u unsupported (v2 expected)\n", csdStructure);
    return false;
  }
  gCardBlocks = (static_cast<uint64_t>(cSize) + 1) * 1024; // (C_SIZE+1) * 512 KiB / 512
  if (!sendCommand(7, gRca << 16, kRespR1b, 0, resp, &status)) {
    IOLog("MMC-DIAG: CMD7 failed status=0x%x\n", status);
    return false;
  }
  if (!sendCommand(16, kBlockSize, kRespR1, 0, resp, &status)) {
    IOLog("MMC-DIAG: CMD16 failed status=0x%x\n", status);
    return false;
  }
  // ACMD6: switch the card to 4-bit, then the host to match.
  if (!sendCommand(55, gRca << 16, kRespR1, 0, resp, &status) ||
      !sendCommand(6, 2, kRespR1, 0, resp, &status)) {
    IOLog("MMC-DIAG: ACMD6 failed status=0x%x (staying 1-bit)\n", status);
  } else {
    setBusWidth(CFG_BUS_WIDTH_4);
  }
  setClock(CONFIG_XNU_MESONMMC_F_MAX_HZ);
  gCardReady = true;
  IOLog("MMC-DIAG: card ready rca=0x%x blocks=%llu (%llu MiB)\n", gRca,
        gCardBlocks, gCardBlocks / 2048);
  return true;
}

// ---- Layout layer ---------------------------------------------------------
// GPT (512-byte LBAs) -> partition named "userdata" -> SHNGROOT
// manifest. The manifest validation mirrors ShengUfs RootLayout.h
// (SHA256 self-check over the first 4064 bytes, window bounds and
// overlap rules, block_size 512 + flags bit 0 marks a window); only
// the GPT geometry differs from the UFS original (4096 -> 512).
struct MmcWindow {
  char name[32];
  uint64_t offset; // bytes from the start of the userdata partition
  uint64_t size;   // bytes
  uint8_t sha256[32];
};

struct MmcLayout {
  uint64_t userdataFirst, userdataLast; // 512-byte LBAs on the card
  uint64_t imageBytes;
  uint32_t windows;
  MmcWindow window[4];
  uint32_t manifestStatus; // 0 ok, 1 no magic, 2 bad version/count, 3 hash, 4 bounds, 5 names, 6 overlap, 7 attributes
};

uint32_t le32(const uint8_t *at)
{
  return uint32_t(at[0]) | (uint32_t(at[1]) << 8) | (uint32_t(at[2]) << 16) |
         (uint32_t(at[3]) << 24);
}

uint64_t le64(const uint8_t *at)
{
  return uint64_t(le32(at)) | (uint64_t(le32(at + 4)) << 32);
}

uint32_t crc32(const uint8_t *data, size_t bytes, bool header)
{
  uint32_t crc = 0xffffffffU;
  for (size_t i = 0; i < bytes; ++i) {
    crc ^= header && i >= 16 && i < 20 ? 0 : data[i];
    for (unsigned bit = 0; bit < 8; ++bit) {
      crc = (crc >> 1) ^ (0xedb88320U & (0U - (crc & 1)));
    }
  }
  return ~crc;
}

bool entryUsed(const uint8_t *entry)
{
  uint8_t used = 0;
  for (unsigned i = 0; i < 16; ++i) {
    used |= entry[i];
  }
  return used != 0;
}

// Reads run through the host layer; scratch is one 32 KiB buffer.
bool findLayout(MmcLayout *layout, uint8_t *scratch)
{
  bzero(layout, sizeof(*layout));
  // GPT header at LBA1.
  if (!readBlocks(1, 1, scratch)) {
    IOLog("MMC-DIAG: layout GPT header read failed\n");
    return false;
  }
  if (memcmp(scratch, "EFI PART", 8) != 0) {
    IOLog("MMC-DIAG: layout no GPT signature\n");
    return false;
  }
  uint32_t headerBytes = le32(scratch + 12);
  uint64_t entriesLba = le64(scratch + 72);
  uint32_t count = le32(scratch + 80);
  uint32_t entrySize = le32(scratch + 84);
  uint32_t entriesCrc = le32(scratch + 88);
  if (le32(scratch + 8) != 0x00010000 || headerBytes < 92 || headerBytes > 512 ||
      crc32(scratch, headerBytes, true) != le32(scratch + 16) || !count ||
      count > 128 || entrySize != 128 || entriesLba < 2 ||
      entriesLba > gCardBlocks - 32) {
    IOLog("MMC-DIAG: layout GPT header rejected rev=0x%x hb=%u count=%u esz=%u elba=%llu\n",
          le32(scratch + 8), headerBytes, count, entrySize,
          (unsigned long long)entriesLba);
    return false;
  }
  uint32_t entryBlocks = (count * 128 + 511) / 512;
  if (!readBlocks(entriesLba, entryBlocks, scratch)) {
    IOLog("MMC-DIAG: layout GPT entries read failed\n");
    return false;
  }
  if (crc32(scratch, count * 128, false) != entriesCrc) {
    IOLog("MMC-DIAG: layout GPT entries CRC mismatch\n");
    return false;
  }
  static const char wanted[] = "userdata";
  bool found = false;
  for (uint32_t index = 0; index < count; ++index) {
    const uint8_t *entry = scratch + index * 128;
    if (!entryUsed(entry)) {
      continue;
    }
    bool match = true;
    for (unsigned c = 0; c < sizeof(wanted); ++c) {
      if (entry[56 + 2 * c] != static_cast<uint8_t>(wanted[c]) ||
          entry[57 + 2 * c] != 0) {
        match = false;
        break;
      }
    }
    if (!match) {
      continue;
    }
    if (found) {
      IOLog("MMC-DIAG: layout duplicate userdata partition\n");
      return false;
    }
    layout->userdataFirst = le64(entry + 32);
    layout->userdataLast = le64(entry + 40);
    found = true;
  }
  if (!found || layout->userdataLast < layout->userdataFirst ||
      layout->userdataLast >= gCardBlocks) {
    IOLog("MMC-DIAG: layout no usable userdata partition\n");
    return false;
  }
  IOLog("MMC-DIAG: userdata partition lba %llu..%llu (%llu MiB)\n",
        (unsigned long long)layout->userdataFirst,
        (unsigned long long)layout->userdataLast,
        (unsigned long long)(layout->userdataLast - layout->userdataFirst + 1) / 2048);
  // Manifest: first 4096 bytes of the partition.
  if (!readBlocks(layout->userdataFirst, 8, scratch)) {
    IOLog("MMC-DIAG: layout manifest read failed\n");
    return false;
  }
  layout->manifestStatus = 1;
  if (memcmp(scratch, "SHNGROOT", 8) != 0) {
    IOLog("MMC-DIAG: layout no SHNGROOT magic (%02x%02x%02x%02x %02x%02x%02x%02x)\n",
          scratch[0], scratch[1], scratch[2], scratch[3], scratch[4], scratch[5],
          scratch[6], scratch[7]);
    return true; // GPT fine; the caller reports the manifest status.
  }
  uint32_t version = le32(scratch + 8), n = le32(scratch + 12);
  uint64_t imageBytes = le64(scratch + 16);
  layout->manifestStatus = 2;
  if (!((version == 1 || version == 2) && n && n <= 4)) {
    IOLog("MMC-DIAG: layout manifest version=%u count=%u rejected\n", version, n);
    return true;
  }
  SHA256_CTX context;
  uint8_t digest[32];
  SHA256_Init(&context);
  SHA256_Update(&context, scratch, 4064);
  SHA256_Final(digest, &context);
  layout->manifestStatus = 3;
  if (memcmp(digest, scratch + 4064, 32) != 0) {
    IOLog("MMC-DIAG: layout manifest hash mismatch\n");
    return true;
  }
  uint64_t partitionBytes = (layout->userdataLast - layout->userdataFirst + 1) * 512ULL;
  layout->manifestStatus = 4;
  bool bounds = imageBytes >= 4096 && !(imageBytes & 4095) && imageBytes <= partitionBytes;
  for (uint32_t index = 0; index < n && bounds; ++index) {
    const uint8_t *entry = scratch + 24 + 128 * index;
    uint64_t offset = le64(entry + 32), size = le64(entry + 40);
    const bool isWindow = le32(entry + 48) == 512 && (le32(entry + 52) & 1);
    if ((offset & 4095) || offset < 4096 || (size & 511) || !size ||
        offset >= imageBytes || size > imageBytes - offset) {
      bounds = false;
      break;
    }
    if (!isWindow || layout->windows == 4) {
      layout->manifestStatus = 7;
      bounds = false;
      break;
    }
    unsigned length = 0;
    while (length < 32 && entry[length] >= 0x20 && entry[length] <= 0x7e) {
      ++length;
    }
    if (!length || length == 32 || entry[length] != 0) {
      layout->manifestStatus = 5;
      bounds = false;
      break;
    }
    for (uint32_t prior = 0; prior < layout->windows; ++prior) {
      const MmcWindow &other = layout->window[prior];
      if (!strcmp(reinterpret_cast<const char *>(entry), other.name)) {
        layout->manifestStatus = 5;
        bounds = false;
        break;
      }
      if (offset < other.offset + ((other.size + 4095) & ~4095ULL) &&
          other.offset < offset + ((size + 4095) & ~4095ULL)) {
        layout->manifestStatus = 6;
        bounds = false;
        break;
      }
    }
    if (!bounds) {
      break;
    }
    MmcWindow &slot = layout->window[layout->windows++];
    memcpy(slot.name, entry, 32);
    slot.name[31] = 0;
    slot.offset = offset;
    slot.size = size;
    memcpy(slot.sha256, entry + 56, 32);
  }
  if (bounds && !layout->windows) {
    layout->manifestStatus = 7;
    bounds = false;
  }
  if (bounds) {
    layout->imageBytes = imageBytes;
    layout->manifestStatus = 0;
    for (uint32_t i = 0; i < layout->windows; ++i) {
      IOLog("MMC-DIAG: window %u \"%s\" offset=%llu size=%llu\n", i,
            layout->window[i].name, (unsigned long long)layout->window[i].offset,
            (unsigned long long)layout->window[i].size);
    }
  }
  return true;
}

} // namespace

// ---- Window block device ----------------------------------------------------
class MesonMmcBlock : public IOBlockStorageDevice {
  OSDeclareDefaultStructors(MesonMmcBlock)
  uint64_t absoluteLba = 0;
  uint64_t bytes = 0;
  char label[32] = {};
  IOLock *windowLock = nullptr;
  bool online = false;
public:
  const char *windowLabel() const { return label; }
  bool isOnline() const { return online; }
  bool configure(const char *name, uint64_t lba, uint64_t size);
  bool start(IOService *provider) override;
  void free() override;
  IOReturn doEjectMedia() override { return kIOReturnUnsupported; }
  IOReturn doFormatMedia(UInt64) override { return kIOReturnNotWritable; }
  UInt32 doGetFormatCapacities(UInt64 *, UInt32) const override { return 0; }
  char *getVendorString() override { return const_cast<char *>("Meson"); }
  char *getProductString() override { return label; }
  char *getRevisionString() override { return const_cast<char *>("1.0"); }
  char *getAdditionalDeviceInfoString() override
  {
    return const_cast<char *>("Meson SD userdata window, read-only");
  }
  IOReturn reportBlockSize(UInt64 *value) override
  {
    *value = kBlockSize;
    return kIOReturnSuccess;
  }
  IOReturn reportEjectability(bool *value) override
  {
    *value = false;
    return kIOReturnSuccess;
  }
  IOReturn reportMaxValidBlock(UInt64 *value) override
  {
    *value = bytes / kBlockSize - 1;
    return kIOReturnSuccess;
  }
  IOReturn reportMediaState(bool *present, bool *changed) override
  {
    *present = online;
    if (changed) {
      *changed = false;
    }
    return kIOReturnSuccess;
  }
  IOReturn reportRemovability(bool *value) override
  {
    *value = false;
    return kIOReturnSuccess;
  }
  IOReturn reportWriteProtection(bool *value) override
  {
    *value = true;
    return kIOReturnSuccess;
  }
  IOReturn doSynchronizeCache() override
  {
    return online ? kIOReturnSuccess : kIOReturnNotReady;
  }
  IOReturn doSynchronize(UInt64, UInt64, IOOptionBits) override
  {
    return doSynchronizeCache();
  }
  IOReturn getWriteCacheState(bool *value) override
  {
    *value = false;
    return kIOReturnSuccess;
  }
  IOReturn setWriteCacheState(bool) override { return kIOReturnUnsupported; }
  IOReturn doAsyncReadWrite(IOMemoryDescriptor *, UInt64, UInt64,
                            IOStorageAttributes *, IOStorageCompletion *) override;
};

OSDefineMetaClassAndStructors(MesonMmcBlock, IOBlockStorageDevice)

bool MesonMmcBlock::configure(const char *name, uint64_t lba, uint64_t size)
{
  if (!name || !size || (size & 511)) {
    return false;
  }
  strlcpy(label, name, sizeof(label));
  absoluteLba = lba;
  bytes = size;
  windowLock = IOLockAlloc();
  return windowLock != nullptr;
}

bool MesonMmcBlock::start(IOService *provider)
{
  if (!windowLock || !IOBlockStorageDevice::start(provider)) {
    return false;
  }
  OSDictionary *characteristics = OSDictionary::withCapacity(1);
  OSString *medium = OSString::withCString(kIOPropertyMediumTypeSolidStateKey);
  if (characteristics && medium &&
      characteristics->setObject(kIOPropertyMediumTypeKey, medium)) {
    setProperty(kIOPropertyDeviceCharacteristicsKey, characteristics);
  }
  OSSafeReleaseNULL(medium);
  OSSafeReleaseNULL(characteristics);
  online = true;
  registerService();
  IOLog("MMC-DIAG: published window \"%s\" lba=%llu bytes=%llu\n", label,
        (unsigned long long)absoluteLba, (unsigned long long)bytes);
  return true;
}

IOReturn MesonMmcBlock::doAsyncReadWrite(IOMemoryDescriptor *buffer, UInt64 block,
                                         UInt64 count, IOStorageAttributes *,
                                         IOStorageCompletion *completion)
{
  if (!buffer || !completion || !completion->action || !count ||
      block >= bytes / kBlockSize || count > bytes / kBlockSize - block ||
      buffer->getLength() < count * kBlockSize) {
    return kIOReturnBadArgument;
  }
  if (buffer->getDirection() != kIODirectionIn) {
    return kIOReturnNotWritable;
  }
  if (!online || !gCardReady) {
    return kIOReturnNotReady;
  }
  IOReturn result = kIOReturnSuccess;
  uint64_t done = 0;
  IOLockLock(windowLock);
  while (done < count) {
    uint32_t n = static_cast<uint32_t>(count - done);
    if (n > kDmaBlocks) {
      n = kDmaBlocks;
    }
    IOLockLock(gControllerLock);
    if (gDmaDesc->prepare(kIODirectionIn) != kIOReturnSuccess) {
      IOLockUnlock(gControllerLock);
      result = kIOReturnIOError;
      break;
    }
    uint32_t resp = 0, status = 0;
    bool ok = sendCommand(n == 1 ? 17 : 18,
                          static_cast<uint32_t>(absoluteLba + block + done),
                          kRespR1, n, &resp, &status);
    gDmaDesc->complete(kIODirectionIn);
    IOLockUnlock(gControllerLock);
    if (!ok || (resp & kR1ErrorMask)) {
      IOLog("MMC-DIAG: window \"%s\" read block=%llu n=%u failed status=0x%x resp=0x%x\n",
            label, (unsigned long long)(block + done), n, status, resp);
      if (n > 1) {
        uint32_t r12 = 0, s12 = 0;
        IOLockLock(gControllerLock);
        sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
        IOLockUnlock(gControllerLock);
      }
      result = kIOReturnIOError;
      break;
    }
    IOByteCount chunkBytes = static_cast<IOByteCount>(n) * kBlockSize;
    if (buffer->writeBytes(done * kBlockSize, gDmaVirt, chunkBytes) != chunkBytes) {
      result = kIOReturnIOError;
      break;
    }
    done += n;
  }
  IOLockUnlock(windowLock);
  completion->action(completion->target, completion->parameter, result,
                     done * kBlockSize);
  return kIOReturnSuccess;
}

void MesonMmcBlock::free()
{
  if (windowLock) {
    IOLockFree(windowLock);
    windowLock = nullptr;
  }
  IOBlockStorageDevice::free();
}

// ---- Root service -----------------------------------------------------------
class MesonMmc : public IOService {
  OSDeclareDefaultStructors(MesonMmc)
  OSSharedPtr<IOMemoryMap> fBaseMap;
  uintptr_t fBase = 0;
  bool startRoot(unsigned mode);
public:
  bool start(IOService *provider) override;
  void stop(IOService *provider) override;
};

OSDefineMetaClassAndStructors(MesonMmc, IOService)

namespace {

MesonMmcBlock *gPendingDevice[4];
unsigned gPublicationOrder[4];
unsigned gPublicationCount;
IOService *gPendingProvider;

void publishThread(void *, wait_result_t)
{
  for (unsigned position = 0; position < gPublicationCount; ++position) {
    unsigned index = gPublicationOrder[position];
    MesonMmcBlock *device = gPendingDevice[index];
    if (!device->start(gPendingProvider)) {
      IOLog("MMC-DIAG: window start failed: %s\n", device->windowLabel());
      continue;
    }
  }
  gPendingProvider->release();
}

bool buildPublicationPlan(const MmcLayout *layout)
{
  unsigned system = layout->windows, os = layout->windows;
  for (unsigned index = 0; index < layout->windows; ++index) {
    if (!strcmp(layout->window[index].name, "SystemOS")) {
      system = index;
    }
    if (!strcmp(layout->window[index].name, "OS")) {
      os = index;
    }
  }
  if (system == layout->windows || os == layout->windows) {
    return false;
  }
  gPublicationOrder[0] = system;
  gPublicationCount = 1;
  for (unsigned index = 0; index < layout->windows; ++index) {
    if (index != system && index != os) {
      gPublicationOrder[gPublicationCount++] = index;
    }
  }
  gPublicationOrder[gPublicationCount++] = os;
  return true;
}

} // namespace

bool MesonMmc::startRoot(unsigned mode)
{
  gControllerBase = fBase;
  IOLog("MMC-DIAG: snapshot clock=0x%x cfg=0x%x status=0x%x irqen=0x%x\n",
        read32(fBase, SD_EMMC_CLOCK), read32(fBase, SD_EMMC_CFG),
        read32(fBase, SD_EMMC_STATUS), read32(fBase, SD_EMMC_IRQ_EN));

  gDmaDesc = IOBufferMemoryDescriptor::inTaskWithPhysicalMask(
      kernel_task,
      static_cast<IOOptionBits>(kIODirectionInOut) |
          static_cast<IOOptionBits>(kIOMemoryPhysicallyContiguous),
      kDmaBytes, 0xffffffffULL);
  if (!gDmaDesc || gDmaDesc->prepare(kIODirectionInOut) != kIOReturnSuccess) {
    IOLog("MMC-DIAG: DMA bounce allocation failed\n");
    return false;
  }
  IOByteCount segLen = 0;
  gDmaPhys = gDmaDesc->getPhysicalSegment(0, &segLen, kIOMemoryMapperNone);
  gDmaVirt = static_cast<uint8_t *>(gDmaDesc->getBytesNoCopy());
  gDmaDesc->complete(kIODirectionInOut);
  if (!gDmaVirt || !gDmaPhys || segLen < kDmaBytes ||
      gDmaPhys + kDmaBytes > 0x100000000ULL) {
    IOLog("MMC-DIAG: DMA bounce unusable phys=0x%llx len=%llu\n",
          (unsigned long long)gDmaPhys, (unsigned long long)segLen);
    return false;
  }
  gControllerLock = IOLockAlloc();
  if (!gControllerLock) {
    IOLog("MMC-DIAG: controller lock allocation failed\n");
    return false;
  }

  if (mode == 1) {
    // Passive probe: one CMD17 against LBA0 at the inherited state.
    // Only CMD_CFG/CMD_DAT/CMD_ARG/STATUS are written.
    uint32_t resp = 0, status = 0;
    if (gDmaDesc->prepare(kIODirectionIn) != kIOReturnSuccess) {
      IOLog("MMC-DIAG: passive probe prepare failed\n");
      return true;
    }
    bool ok = sendCommand(17, 0, kRespR1, 1, &resp, &status);
    gDmaDesc->complete(kIODirectionIn);
    IOLog("MMC-DIAG: passive CMD17 ok=%u status=0x%x resp=0x%x first16=%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x sig510=%02x%02x\n",
          ok ? 1 : 0, status, resp, gDmaVirt[0], gDmaVirt[1], gDmaVirt[2],
          gDmaVirt[3], gDmaVirt[4], gDmaVirt[5], gDmaVirt[6], gDmaVirt[7],
          gDmaVirt[8], gDmaVirt[9], gDmaVirt[10], gDmaVirt[11], gDmaVirt[12],
          gDmaVirt[13], gDmaVirt[14], gDmaVirt[15], gDmaVirt[510], gDmaVirt[511]);
    return true;
  }

  if (!initCard()) {
    IOLog("MMC-DIAG: card init failed\n");
    return false;
  }

  uint8_t *scratch = static_cast<uint8_t *>(IOMalloc(32768));
  if (!scratch) {
    return false;
  }
  MmcLayout *layout = static_cast<MmcLayout *>(IOMalloc(sizeof(MmcLayout)));
  bool parsed = layout && findLayout(layout, scratch);
  if (!parsed || layout->manifestStatus != 0) {
    IOLog("MMC-DIAG: layout unusable parsed=%u manifestStatus=%u\n",
          parsed ? 1 : 0, parsed ? layout->manifestStatus : 99);
    if (layout) {
      IOFree(layout, sizeof(MmcLayout));
    }
    IOFree(scratch, 32768);
    return false;
  }
  // Identity check the probe plan relies on: FNV of each window's
  // first 64 KiB, comparable against the image file offline.
  for (uint32_t i = 0; i < layout->windows; ++i) {
    uint64_t headLba = layout->userdataFirst + layout->window[i].offset / 512;
    if (readBlocks(headLba, 128, scratch)) {
      IOLog("MMC-DIAG: window \"%s\" head fnv1a64=0x%llx\n", layout->window[i].name,
            (unsigned long long)fnv1a64(scratch, 65536));
    } else {
      IOLog("MMC-DIAG: window \"%s\" head read failed\n", layout->window[i].name);
    }
  }
  if (mode == 2) {
    IOFree(layout, sizeof(MmcLayout));
    IOFree(scratch, 32768);
    return true;
  }

  if (!buildPublicationPlan(layout)) {
    IOLog("MMC-DIAG: root windows require distinct OS and SystemOS\n");
    IOFree(layout, sizeof(MmcLayout));
    IOFree(scratch, 32768);
    return false;
  }
  gPendingProvider = this;
  for (unsigned index = 0; index < layout->windows; ++index) {
    MesonMmcBlock *device = OSTypeAlloc(MesonMmcBlock);
    uint64_t lba = layout->userdataFirst + layout->window[index].offset / 512;
    if (!device || !device->init(static_cast<OSDictionary *>(nullptr)) ||
        !device->configure(layout->window[index].name, lba,
                           layout->window[index].size) ||
        !device->attach(this)) {
      IOLog("MMC-DIAG: window configure failed: %s\n", layout->window[index].name);
      IOFree(layout, sizeof(MmcLayout));
      IOFree(scratch, 32768);
      return false;
    }
    gPendingDevice[index] = device;
  }
  IOFree(layout, sizeof(MmcLayout));
  IOFree(scratch, 32768);

  retain();
  thread_t thread = nullptr;
  if (kernel_thread_start(publishThread, this, &thread) != KERN_SUCCESS) {
    release();
    IOLog("MMC-DIAG: publisher thread creation failed\n");
    return false;
  }
  thread_deallocate(thread);
  return true;
}

bool MesonMmc::start(IOService *provider)
{
  if (!IOService::start(provider)) {
    return false;
  }
  unsigned mode = 0;
  PE_parse_boot_argn("meson-mmc", &mode, sizeof(mode));
  if (!mode) {
    return true; // Inert unless requested (NativeEmmc pattern).
  }
  IOLog("MMC-DIAG: start mode=%u\n", mode);
  fBase = mapPhys(kRegBase, kRegSize, fBaseMap);
  if (!fBase) {
    IOLog("MMC-DIAG: register map failed\n");
    return false;
  }
  return startRoot(mode);
}

void MesonMmc::stop(IOService *provider)
{
  IOService::stop(provider);
}
