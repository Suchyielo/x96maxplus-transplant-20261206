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
//   meson-mmc-wd=1  arm the v1.11 heartbeat thread. Off by default since
//                   v1.11.3: its first IOSleep(5000) never returns, so the
//                   timer probes on the bulk summary line carry the round.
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
#include <mach/mach_time.h>
#include <pexpert/pexpert.h>
#include <kern/debug.h>

// Cache maintenance for DMA, declared exactly as the ecosystem's
// proven native transport declares it (NativeEmmc.cpp:13). This
// port's IOBufferMemoryDescriptor prepare/complete does not by
// itself keep CPU reads coherent with device writes here
// (notes/58, hypothesis HA): without an explicit flush the CPU
// can keep reading the bounce buffer's stale (zero) cache lines
// after a transfer that completed cleanly.
extern "C" void flush_dcache64(uint64_t addr, unsigned count, int phys);

namespace {

// ---- v1.11.3 platform timer probes ---------------------------------------
// IOSleep is a *blocking* delay in this build, not a spin:
// ml_delay_should_spin() returns FALSE until cpu_idle_latency is set
// (osfmk/arm64/machine_routines.c:2480), so delay_for_interval() takes
// assert_wait_deadline() + thread_block() and can only return when the
// rtclock deadline wakeup fires. b22 (v1.11.1) and b23 (v1.11.2) both
// failed to print a single heartbeat, and b23 proved the thread body
// started ("wd thread entered"), so the deadline wakeup is the suspect
// rather than thread creation or the gate condition.
//
// These probes answer "is the virtual timer serviced at all" from the
// bulk summary line that already prints, so they need no extra thread,
// no timer and no wakeup of their own:
//   abs  mach_absolute_time()     kernel absolute time
//   cntv CNTVCT_EL0 raw           hardware counter, kernel-independent
//   tval CNTV_TVAL_EL0 raw        armed deadline countdown, signed 32-bit
//   tmr  armcpu_timer_interrupts  GIC virtual timer PPI 27 entries
//   tl   1 if armcpu_timer_interrupts resolved at link time
// The counter is referenced weakly, so a tree without ArmCpu still links
// and reports tl=0 instead of failing the build.
extern "C" volatile uint64_t armcpu_timer_interrupts __attribute__((weak));

inline uint64_t mmcRawCntvct()
{
  uint64_t value = 0;
  __asm__ volatile ("isb\n\tmrs %0, cntvct_el0" : "=r" (value));
  return value;
}

inline uint32_t mmcRawTval()
{
  // Read as 64-bit then narrow: ArmCpu::timerTaken does exactly this
  // (ArmCpu.cpp:272) because "mrs %0, cntv_tval_el0" with a 32-bit
  // operand trips -Werror,-Wasm-operand-widths (r29 build stop).
  uint64_t value = 0;
  __asm__ volatile ("mrs %0, cntv_tval_el0" : "=r" (value));
  return static_cast<uint32_t>(value);
}

inline uint64_t mmcTimerInterrupts()
{
  return (&armcpu_timer_interrupts != nullptr) ? armcpu_timer_interrupts : 0;
}

inline uint32_t mmcTimerProbeLinked()
{
  return (&armcpu_timer_interrupts != nullptr) ? 1 : 0;
}

// ---- v1.11.4 probes: the layers between the timer line and the handler ----
// b24 read armcpu_timer_interrupts == 0 across 21 samples while the comparator
// (CVAL, reconstructed from tval) was armed and always overdue: the timer was
// asserting and the interrupt was never taken. These read the layers above it.
//   daif  CPU interrupt mask now (bit7 I, bit6 F)
//   ctl   CNTV_CTL_EL0 (bit0 ENABLE, bit1 IMASK, bit2 ISTATUS)
//   g[]   ArmCpu's post-enable snapshot, constant (0 IGROUPR0, 1 ISENABLER0)
//   live  ISENABLER0 / PMR / CTLR read now: separates "never landed" from
//         "landed then overwritten", which the snapshot alone cannot
//   id/ph armcpu_irq_id / armcpu_irq_phase: 1023/0 means the IRQ handler
//         never ran at all, so the fault sits in vector / CPU interface / DAIF
//   ipi   armcpu_ipi_interrupts: second witness from the same handler
// Every counter is weak, so a tree without ArmCpu still links (lk=0).
extern "C" volatile uint64_t armcpu_ipi_interrupts __attribute__((weak));
extern "C" volatile uint64_t armcpu_spi_unhandled __attribute__((weak));
extern "C" volatile uint32_t armcpu_irq_id __attribute__((weak));
extern "C" volatile uint32_t armcpu_irq_phase __attribute__((weak));
extern "C" volatile uint32_t armcpu_gic_boot[8] __attribute__((weak));
extern "C" void armcpu_gic_sample(uint32_t out[3]) __attribute__((weak));

struct MmcGicLive {
  uint32_t isen;
  uint32_t pmr;
  uint32_t ctlr;
  uint32_t ok;
};

inline uint32_t mmcDaif()
{
  uint64_t value = 0;
  __asm__ volatile ("mrs %0, daif" : "=r" (value));
  return static_cast<uint32_t>(value);
}

inline uint32_t mmcCntvCtl()
{
  uint64_t value = 0;
  __asm__ volatile ("mrs %0, cntv_ctl_el0" : "=r" (value));
  return static_cast<uint32_t>(value);
}

inline MmcGicLive mmcGicLive()
{
  MmcGicLive out = { 0xffffffffU, 0xffffffffU, 0xffffffffU, 0 };
  if (&armcpu_gic_sample != nullptr) {
    uint32_t v[3] = { 0, 0, 0 };
    armcpu_gic_sample(v);
    out.isen = v[0];
    out.pmr = v[1];
    out.ctlr = v[2];
    out.ok = 1;
  }
  return out;
}

inline uint32_t mmcGicBoot(unsigned index)
{
  return (&armcpu_gic_boot[0] != nullptr) ? armcpu_gic_boot[index] : 0xffffffffU;
}

inline uint32_t mmcIrqId()
{
  return (&armcpu_irq_id != nullptr) ? armcpu_irq_id : 0xffffffffU;
}

inline uint32_t mmcIrqPhase()
{
  return (&armcpu_irq_phase != nullptr) ? armcpu_irq_phase : 0xffffffffU;
}

inline uint64_t mmcIpi()
{
  return (&armcpu_ipi_interrupts != nullptr) ? armcpu_ipi_interrupts : 0;
}

inline uint64_t mmcSpiUnhandled()
{
  return (&armcpu_spi_unhandled != nullptr) ? armcpu_spi_unhandled : 0;
}

// ---- v1.11.5 probes: who shut the CPU interface down --------------------
// b25 showed live GICC_CTLR == 0 with the timer asserting and IRQs unmasked.
// ArmCpu::quiesceCPU() is the only returning path that clears Group 1, so its
// call count is the direct attribution; haltCPU() is its companion.
// armcpu_gic_family() reports which backend mapGic() selected (1 = GICv2),
// which decides whether GICC_CTLR or ICC_IGRPEN1_EL1 is the master enable.
extern "C" volatile uint32_t armcpu_quiesce_calls __attribute__((weak));
extern "C" volatile uint32_t armcpu_halt_calls __attribute__((weak));
extern "C" uint32_t armcpu_gic_family(void) __attribute__((weak));

inline uint32_t mmcQuiesceCalls()
{
  return (&armcpu_quiesce_calls != nullptr) ? armcpu_quiesce_calls : 0xffffffffU;
}

inline uint32_t mmcHaltCalls()
{
  return (&armcpu_halt_calls != nullptr) ? armcpu_halt_calls : 0xffffffffU;
}

inline uint32_t mmcGicFamily()
{
  return (&armcpu_gic_family != nullptr) ? armcpu_gic_family() : 0xffffffffU;
}

// v1.11.6: one-shot GIC write test, run from the driver rather than from
// ArmCpu's init path, to separate "the enable write does not stick" from
// "the enable writes land but something clears them later".
extern "C" void armcpu_gic_try_enable(uint32_t out[10]) __attribute__((weak));

inline void mmcGicTryEnable(uint32_t out[10])
{
  for (unsigned i = 0; i < 10; i++) {
    out[i] = 0xffffffffU;
  }
  if (&armcpu_gic_try_enable != nullptr) {
    armcpu_gic_try_enable(out);
  }
}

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
constexpr uint32_t kMaxCmdBlocks = 511;  // CMD_CFG LENGTH field is 9 bits (notes/55)
constexpr uint32_t kDmaBlocks = 512;   // 256 KiB bounce, < 4 GiB phys
constexpr uint32_t kDmaBytes = kDmaBlocks * kBlockSize;
// Layout/FNV scratch: the largest single consumer is the
// window-head identity read (128 blocks = 64 KiB). v1.7.1:
// this was 32 KiB while the FNV read writes and hashes
// 64 KiB — a latent 2x heap overflow that stayed hidden
// until the warm path first succeeded (b9, E0091).

// ---- SD_EMMC registers (U-Boot meson_gx_mmc.h) ----------------------------
constexpr uint32_t SD_EMMC_CLOCK = 0x00;
constexpr uint32_t SD_EMMC_START = 0x40;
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

constexpr uint32_t CFG_BUS_WIDTH_MASK = 3u << 0;
constexpr uint32_t CFG_BUS_WIDTH_1 = 0u;
constexpr uint32_t CFG_BUS_WIDTH_4 = 1u;
constexpr uint32_t CFG_BL_LEN_MASK = 0xfu << 4;
constexpr uint32_t CFG_BL_LEN_512 = 9u << 4;
constexpr uint32_t CFG_RESP_TIMEOUT_MASK = 0xfu << 8;
constexpr uint32_t CFG_RESP_TIMEOUT_256 = 8u << 8;
constexpr uint32_t CFG_RC_CC_MASK = 0xfu << 12;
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

// SD_EMMC_CLOCK fields (U-Boot meson_gx_mmc.h): divider [5:0],
// source [7:6] (0 = 24 MHz oscillator, 1 = 1 GHz DIV2). Phase and
// always-on bits are inherited state and are preserved by
// setClock (phase is a refuted variable on this board, notes/57).
constexpr uint32_t CLK_DIV_MASK = 0x3fu;
constexpr uint32_t CLK_SRC_MASK = 3u << 6;
constexpr uint32_t CLK_SRC_24M = 0u << 6;
constexpr uint32_t CLK_SRC_DIV2 = 1u << 6;

// JEDEC R1 response error bits (same mask NativeEmmc uses).
constexpr uint32_t kR1ErrorMask = 0xFDF9A080U;

constexpr uint32_t kScratchBytes = 65536;

// ---- Globals shared by the root service and the window devices ------------
IOLock *gControllerLock = nullptr;
uintptr_t gControllerBase = 0;
IOBufferMemoryDescriptor *gDmaDesc = nullptr;
uint8_t *gDmaVirt = nullptr;
uint64_t gDmaPhys = 0;
bool gDiagVerbose = false;
bool gBulkPhase = false;
uint64_t gBulkReads = 0;
uint64_t gBulkBlocks = 0;
// v1.11 watchdog (notes/77): the bulk path is fully polled and every
// step inside doAsyncReadWrite is time-bounded except the two lock
// waits and buffer->writeBytes, so a silent stall leaves no trace
// in the completion counters (b17/b19/b21 all stopped exactly on a
// summary line). Stage records name the last step each window's
// in-flight request entered; the watchdog thread below prints them
// with ages, so a stall identifies its step, and a live kernel
// keeps printing heartbeats while it waits.
enum MmcStage : uint32_t {
  kStageIdle = 0,
  kStageLockWait = 1,
  kStagePrepare = 2,
  kStageSend = 3,
  kStageCmd12 = 4,
  kStageWriteBytes = 5,
};
struct MmcStageRec {
  volatile uint32_t stage = 0;
  volatile uint64_t sinceAbs = 0;
  volatile uint64_t block = 0;
  volatile uint32_t count = 0;
};
MmcStageRec gStageRec[3] = {};
volatile uint64_t gLastChunkDoneAbs = 0;
bool gWatchdogStarted = false;

inline void stageSet(uint32_t slot, uint32_t stage, uint64_t block,
                     uint32_t count)
{
  if (slot >= 3) {
    return;
  }
  gStageRec[slot].block = block;
  gStageRec[slot].count = count;
  gStageRec[slot].sinceAbs = mach_absolute_time();
  gStageRec[slot].stage = stage;
}

inline uint64_t absToMs(uint64_t absDelta)
{
  // v1.11.1: absolutetime_to_nanoseconds (<kern/clock.h>, already
  // included) instead of mach_timebase_info: in this tree the
  // latter's parameter is a C++ reference type and the call does
  // not compile (R27 build stop, E0120).
  uint64_t nanos = 0;
  absolutetime_to_nanoseconds(absDelta, &nanos);
  return nanos / 1000000ULL;
}
// v1.10: the verified SHNGROOT manifest entries (128 B each, slot
// 0 = "OS", slot 1 = "SystemOS"), retained at layout parse for the
// BOOT_MANIFEST hook's per-volume digest (the manifest block is
// SHA256-verified before any entry is trusted).
uint8_t gWindowEntry[2][128] = {};
bool gWindowEntryValid[2] = {};
bool gCardReady = false;
uint64_t gCardBlocks = 0;
uint32_t gRca = 0;

// v1.9: once windows are published, the data path goes quiet. b12
// measured ~11 diagnostic prints (plus two settle pauses) per read
// chunk at 115200 baud, capping bulk throughput near 1 MB/s while
// launchd paged the dyld cache (E0102). Layout, publication, hook
// and failure prints stay on; only sendCommand's per-command
// success chatter (and its settle pause, whose stale-edge question
// F0064/F0067 settled) is gated, and the per-chunk read-ok line
// becomes a periodic counter summary.
inline bool diagOn()
{
  return gDiagVerbose && !gBulkPhase;
}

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

// Bounded pause that cannot wedge: the kernel delay primitive
// never returned on this port (E0083 — the v1.5.2 settle hang and
// every cold-init hang sit on one of its call sites), so pauses
// are counted STATUS reads, proven cheap and safe here.
void spinPause(uint32_t reads)
{
  uintptr_t base = gControllerBase;
  for (uint32_t i = 0; i < reads; ++i) {
    (void)read32(base, SD_EMMC_STATUS);
  }
}

// Cache maintenance around device writes to the DMA bounce
// buffer, mirroring NativeEmmc's read path verbatim in shape:
// clean & invalidate before the device writes to DRAM, then
// barrier + invalidate after completion so CPU reads observe
// the DMA-written contents (notes/58 section 7 item 1).
void cacheCleanBeforeDma(uint32_t bytes)
{
  flush_dcache64(gDmaPhys, bytes, 1);
  __asm__ volatile("dsb sy" ::: "memory");
}

void cacheInvalidateAfterDma(uint32_t bytes)
{
  __asm__ volatile("dsb sy" ::: "memory");
  flush_dcache64(gDmaPhys, bytes, 1);
  __asm__ volatile("dsb sy" ::: "memory");
}

// Set the SD clock rate. Source/divider selection follows
// U-Boot meson_mmc_config_clock (24 MHz source up to 16 MHz,
// the 1 GHz DIV2 source above); phase and always-on bits are
// preserved from the inherited register (notes/58 section 8:
// only the rate is the variable under repair). Settling is a
// spinPause — the v1.5 removal of this function was collateral
// of the kernel-delay hang (F0065), which spinPause removes.
void setClock(uint32_t rate)
{
  uintptr_t base = gControllerBase;
  uint32_t srcHz = rate > 16000000 ? 1000000000U : 24000000U;
  uint32_t div = (srcHz + rate - 1) / rate;
  if (div > 63) {
    div = 63;
  }
  if (div == 0) {
    div = 1;
  }
  uint32_t clock = read32(base, SD_EMMC_CLOCK);
  clock = (clock & ~(CLK_DIV_MASK | CLK_SRC_MASK)) |
          (rate > 16000000 ? CLK_SRC_DIV2 : CLK_SRC_24M) | div;
  write32(base, SD_EMMC_CLOCK, clock);
  spinPause(20000);
}

// Issue one command. When blocks > 0 the transfer is a read of
// blocks * 512 bytes into the DMA bounce buffer (physical gDmaPhys).
// Mirrors U-Boot meson_mmc_setup_cmd/setup_addr/send_cmd.
bool sendCommand(uint32_t index, uint32_t arg, RespKind resp, uint32_t blocks,
                 uint32_t *respOut, uint32_t *statusOut)
{
  uintptr_t base = gControllerBase;
  // Linux meson_mmc_request stops the descriptor engine before
  // every command ("Stop execution"); the vendor U-Boot on this
  // box may leave it busy. A no-op when the engine is idle.
  write32(base, SD_EMMC_START, 0);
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
    if (blocks == 1) {
      // Mainline single-block form (meson-gx-mmc.c start_cmd):
      // LENGTH carries the byte count — 512, which the 9-bit
      // field truncates to 0 — and BLOCK_MODE stays clear; the
      // controller transfers CFG bl_len bytes. U-Boot's
      // BLOCK_MODE|1 encoding also works on this box (k10/b5),
      // so this is variable elimination (notes/58 section 7
      // item 3), not a bug fix; attribution is waived in
      // advance under checklist rule 8.
      cmd |= CMD_CFG_DATA_IO | (kBlockSize & CMD_CFG_LENGTH_MASK);
    } else {
      cmd |= CMD_CFG_DATA_IO | CMD_CFG_BLOCK_MODE |
             (blocks & CMD_CFG_LENGTH_MASK);
    }
    dataPhys = static_cast<uint32_t>(gDmaPhys);
  }
  write32(base, SD_EMMC_STATUS, STATUS_MASK);
  if (diagOn()) {
    IOLog("MMC-DIAG: cmd pre status=0x%x\n", read32(base, SD_EMMC_STATUS));
  }
  write32(base, SD_EMMC_CMD_CFG, cmd);
  write32(base, SD_EMMC_CMD_DAT, dataPhys);
  write32(base, SD_EMMC_CMD_RSP, 0);
  write32(base, SD_EMMC_CMD_ARG, arg);
  if (diagOn()) {
    IOLog("MMC-DIAG: cmd%u issued arg=0x%x cfg=0x%x dat=0x%x\n", index, arg,
          cmd, dataPhys);
  }

  uint32_t status = 0;
  // Polled completion: identification commands finish in well under
  // a millisecond; data reads of 64 KiB at 400 kHz take ~1.3 s worst
  // case during probing, so allow a generous bound and report.
  unsigned spin = 0;
  for (; spin < 2000000; ++spin) {
    status = read32(base, SD_EMMC_STATUS);
    if (status & STATUS_END_OF_CHAIN) {
      break;
    }
    // No delay call in this loop (E0083): the STATUS read itself
    // paces it, and the spin bound caps the total wait.
    if (diagOn() && spin != 0 && (spin % 200000) == 0) {
      IOLog("MMC-DIAG: poll spin=%u status=0x%x\n", spin, status);
    }
  }
  if (diagOn()) {
    IOLog("MMC-DIAG: poll exit spin=%u status=0x%x\n", spin, status);
  }
  if (diagOn()) {
    // Settle window: if the poll exited on a stale completion
    // edge, a real transfer lands inside this pause and the
    // settled status (and the caller's data) shows it. v1.6: the
    // pause is spinPause, not the kernel delay primitive — the
    // v1.5.2 build hung inside exactly that call here (E0083).
    spinPause(200000);
    IOLog("MMC-DIAG: poll settled status=0x%x\n",
          read32(base, SD_EMMC_STATUS));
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

void setBusWidth(uint32_t code)
{
  uintptr_t base = gControllerBase;
  uint32_t cfg = read32(base, SD_EMMC_CFG);
  cfg = (cfg & ~CFG_BUS_WIDTH_MASK) | code;
  write32(base, SD_EMMC_CFG, cfg);
}

// v1.11: watchdog thread. Once the bulk phase begins it prints one
// heartbeat line every ~5 s: completion counters, the age of the
// last completed chunk, each window's in-flight stage with its age,
// block and count, and the controller STATUS/START snapshot. It
// only reads globals and registers; it never touches the locks or
// the transfer path.
void watchdogThread(void *, wait_result_t)
{
  // v1.11.2: b22 ran v1.11.1 with zero wd lines despite the launch
  // block provably executing and kernel_thread_start succeeding
  // (E0122). Entry + first-gate prints separate "thread never ran"
  // from "loop never prints" from "gate permanently closed".
  IOLog("MMC-DIAG: wd thread entered\n");
  bool gatePrinted = false;
  while (true) {
    IOSleep(5000);
    if (!gBulkPhase || !gControllerBase) {
      if (!gatePrinted) {
        gatePrinted = true;
        IOLog("MMC-DIAG: wd gate closed bulk=%d base=0x%lx\n",
              gBulkPhase ? 1 : 0, (unsigned long)gControllerBase);
      }
      continue;
    }
    uint64_t now = mach_absolute_time();
    int64_t doneAge = gLastChunkDoneAbs
        ? static_cast<int64_t>(absToMs(now - gLastChunkDoneAbs)) : -1;
    int64_t age0 = gStageRec[0].sinceAbs
        ? static_cast<int64_t>(absToMs(now - gStageRec[0].sinceAbs)) : -1;
    int64_t age1 = gStageRec[1].sinceAbs
        ? static_cast<int64_t>(absToMs(now - gStageRec[1].sinceAbs)) : -1;
    IOLog("MMC-DIAG: wd reads=%llu blocks=%llu done_age_ms=%lld "
          "status=0x%x start=0x%x "
          "w0 stage=%u age_ms=%lld blk=%llu n=%u "
          "w1 stage=%u age_ms=%lld blk=%llu n=%u\n",
          (unsigned long long)gBulkReads,
          (unsigned long long)gBulkBlocks, (long long)doneAge,
          read32(gControllerBase, SD_EMMC_STATUS),
          read32(gControllerBase, SD_EMMC_START),
          gStageRec[0].stage, (long long)age0,
          (unsigned long long)gStageRec[0].block, gStageRec[0].count,
          gStageRec[1].stage, (long long)age1,
          (unsigned long long)gStageRec[1].block, gStageRec[1].count);
  }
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
    cacheCleanBeforeDma(n * kBlockSize);
    uint32_t resp = 0, status = 0;
    bool ok = sendCommand(n == 1 ? 17 : 18, static_cast<uint32_t>(lba + done),
                          kRespR1, n, &resp, &status);
    gDmaDesc->complete(kIODirectionIn);
    cacheInvalidateAfterDma(n * kBlockSize);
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
    if (n > 1) {
      // NativeEmmc discipline (notes/55): a multi-block read is
      // explicitly stopped on the success path too, not only on
      // errors — the card otherwise stays in streaming state.
      uint32_t r12 = 0, s12 = 0;
      sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
    }
    IOLog("MMC-DIAG: read lba=%llu n=%u ok resp=0x%x\n", lba + done, n, resp);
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
  IOLog("MMC-DIAG: init: begin clock=0x%x cfg=0x%x status=0x%x start=0x%x\n",
        read32(base, SD_EMMC_CLOCK), read32(base, SD_EMMC_CFG),
        read32(base, SD_EMMC_STATUS), read32(base, SD_EMMC_START));
  write32(base, SD_EMMC_IRQ_EN, 0);
  IOLog("MMC-DIAG: init: irq off\n");
  write32(base, SD_EMMC_STATUS, STATUS_MASK);
  IOLog("MMC-DIAG: init: status cleared st=0x%x\n",
        read32(base, SD_EMMC_STATUS));
  // v1.7: identification runs at 400 kHz (notes/58 section 8:
  // the inherited tens-of-MHz clock is the lead suspect for the
  // CMD8 RESP_ERR — the identification window is 100-400 kHz and
  // mainline's f_min is 400 kHz). The v1.5 removal of this write
  // was collateral of the kernel-delay hang (F0065); setClock
  // now settles with spinPause.
  setClock(400000);
  IOLog("MMC-DIAG: init: clock set 400k reg=0x%x\n",
        read32(base, SD_EMMC_CLOCK));
  uint32_t cfg = read32(base, SD_EMMC_CFG);
  // Mask-then-set every field (U-Boot set_ios discipline): the
  // v1.5 form OR-ed resp_timeout onto the inherited value and
  // produced 15 instead of 8 (notes/58 section 2.2). AUTO_CLK
  // stays clear through identification (section 8 suspect 2);
  // attribution for the clock + auto_clk pair is joint.
  cfg &= ~(CFG_SDCLK_ALWAYS_ON | CFG_AUTO_CLK | CFG_RESP_TIMEOUT_MASK |
           CFG_RC_CC_MASK | CFG_BL_LEN_MASK | CFG_BUS_WIDTH_MASK);
  cfg |= CFG_RESP_TIMEOUT_256 | CFG_RC_CC_16 | CFG_BL_LEN_512 |
         CFG_BUS_WIDTH_1;
  write32(base, SD_EMMC_CFG, cfg);
  IOLog("MMC-DIAG: init: cfg written 0x%x\n", read32(base, SD_EMMC_CFG));

  uint32_t resp[4] = {};
  uint32_t status = 0;
  if (!sendCommand(0, 0, kRespNone, 0, nullptr, &status)) {
    IOLog("MMC-DIAG: CMD0 failed status=0x%x\n", status);
    return false;
  }
  spinPause(20000);
  if (!sendCommand(8, 0x1aa, kRespR7, 0, resp, &status) ||
      (resp[0] & 0xff) != 0xaa) {
    IOLog("MMC-DIAG: CMD8 failed status=0x%x resp=0x%x (legacy cards unsupported)\n",
          status, resp[0]);
    return false;
  }
  IOLog("MMC-DIAG: init: cmd8 ok\n");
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
      spinPause(200000);
    }
  }
  if (!ready || !(ocr & 0x40000000)) {
    IOLog("MMC-DIAG: ACMD41 not ready or not SDHC/SDXC ocr=0x%x\n", ocr);
    return false;
  }
  IOLog("MMC-DIAG: init: acmd41 ready ocr=0x%x\n", ocr);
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
  IOLog("MMC-DIAG: init: card rca=0x%x blocks=%llu\n", gRca,
        (unsigned long long)gCardBlocks);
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
  // v1.7: restore the transfer clock now that identification
  // is done (the v1.5 skip assumed CLOCK was never written on
  // this path; that assumption ended with the 400 kHz write
  // above).
  setClock(CONFIG_XNU_MESONMMC_F_MAX_HZ);
  IOLog("MMC-DIAG: init: full-speed clock set reg=0x%x\n",
        read32(base, SD_EMMC_CLOCK));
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
  uint64_t diskBlocks;                  // GPT last usable LBA + 1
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

// Reads run through the host layer; scratch is one 64 KiB buffer.
// Layout discovery is retried as a whole (notes/55: the
// reference drivers all retry; our failures are intermittent bad
// DATA under clean completion, so the retry unit is
// read+validate, not the bare read). Three attempts; sendCommand
// re-clears STATUS on every command, so attempts start clean.
bool findLayoutOnce(MmcLayout *layout, uint8_t *scratch);
bool findLayout(MmcLayout *layout, uint8_t *scratch)
{
  for (unsigned attempt = 1; attempt <= 3; ++attempt) {
    if (findLayoutOnce(layout, scratch)) {
      return true;
    }
    if (attempt < 3) {
      IOLog("MMC-DIAG: layout attempt %u failed, retrying\n", attempt);
    }
  }
  return false;
}

bool findLayoutOnce(MmcLayout *layout, uint8_t *scratch)
{
  bzero(layout, sizeof(*layout));
  // GPT header at LBA1.
  if (!readBlocks(1, 1, scratch)) {
    IOLog("MMC-DIAG: layout GPT header read failed\n");
    return false;
  }
  if (gDiagVerbose) {
    // Discriminating diagnostic (notes/58 section 6, experiment
    // 1): read the DMA page back through an uncached mapping.
    // Cached-path data (scratch, printed below on failure) vs
    // this uncached view settles HA (stale CPU cache) against
    // HB (DMA never wrote) in the same boot.
    OSSharedPtr<IOMemoryMap> keep;
    uintptr_t uncached = mapPhys(gDmaPhys, kBlockSize, keep);
    if (uncached) {
      const uint8_t *raw = reinterpret_cast<const uint8_t *>(uncached);
      IOLog("MMC-DIAG: layout uncached head=%02x %02x %02x %02x %02x %02x "
            "%02x %02x %02x %02x %02x %02x %02x %02x %02x %02x "
            "tail510=%02x %02x\n",
            raw[0], raw[1], raw[2], raw[3], raw[4], raw[5], raw[6], raw[7],
            raw[8], raw[9], raw[10], raw[11], raw[12], raw[13], raw[14],
            raw[15], raw[510], raw[511]);
    }
  }
  if (memcmp(scratch, "EFI PART", 8) != 0) {
    IOLog("MMC-DIAG: layout no GPT signature\n");
    IOLog("MMC-DIAG: layout head=%02x %02x %02x %02x %02x %02x %02x %02x "
          "%02x %02x %02x %02x %02x %02x %02x %02x tail510=%02x %02x\n",
          scratch[0], scratch[1], scratch[2], scratch[3], scratch[4],
          scratch[5], scratch[6], scratch[7], scratch[8], scratch[9],
          scratch[10], scratch[11], scratch[12], scratch[13], scratch[14],
          scratch[15], scratch[510], scratch[511]);
    return false;
  }
  uint32_t headerBytes = le32(scratch + 12);
  uint64_t entriesLba = le64(scratch + 72);
  uint32_t count = le32(scratch + 80);
  uint32_t entrySize = le32(scratch + 84);
  uint32_t entriesCrc = le32(scratch + 88);
  layout->diskBlocks = le64(scratch + 48) + 1;
  if (le32(scratch + 8) != 0x00010000 || headerBytes < 92 || headerBytes > 512 ||
      crc32(scratch, headerBytes, true) != le32(scratch + 16) || !count ||
      count > 128 || entrySize != 128 || entriesLba < 2 ||
      (gCardBlocks && entriesLba > gCardBlocks - 32)) {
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
      (gCardBlocks && layout->userdataLast >= gCardBlocks)) {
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
    int entrySlot = !strcmp(slot.name, "OS") ? 0 :
                    !strcmp(slot.name, "SystemOS") ? 1 : -1;
    if (entrySlot >= 0) {
      memcpy(gWindowEntry[entrySlot], entry, 128);
      gWindowEntryValid[entrySlot] = true;
    }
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
  uint32_t stageSlot = 2;
public:
  const char *windowLabel() const { return label; }
  bool isOnline() const { return online; }
  bool isRootWindow() const { return !strcmp(label, "OS"); }
  bool isTrustedWindow() const { return isRootWindow() || !strcmp(label, "SystemOS"); }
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

// ---- Owner-root hooks (WP12c-3 stage 1, notes/50) --------------------------
// Port of NativeEmmc.cpp:866-1040 with three substitutions: the block class,
// the volume UUIDs (our IPSW's measured values, E0068; the same constants
// board.toml [root] carries for the kernel side), and the master switch
// boot-arg (meson-mmc-root, mirroring native-emmc-root). The kernel-side
// consumer is offline-owner-root-binding-audit.patch: with
// XNU_OWNER_ROOT_AUDIT it records the decision at the bsd_init root-auth
// point, with XNU_OWNER_ROOT_TRUST a positive decision here suppresses the
// "rootvp not authenticated" panic for a read-only mount. Two MMC-DIAG
// prints are ours (the reference is silent): the stage-1 boot must show
// the hook's verdict in the log.

static const char *const kOsVolumeUuid = "04769D26-2CA0-4825-B443-E2E5F88300F2";
static const char *const kSystemOsVolumeUuid = "8846FE78-2910-4297-AF97-D59BB6F8FC16";

static char meson_uuid_fold(char value)
{
  return value >= 'a' && value <= 'z' ? value - ('a' - 'A') : value;
}

static bool meson_uuid_equals(const char *left, const char *right)
{
  if (!left || !right) {
    return false;
  }
  while (*left && *right) {
    if (meson_uuid_fold(*left++) != meson_uuid_fold(*right++)) {
      return false;
    }
  }
  return !*left && !*right;
}

static const char *meson_window_for_uuid(const char *uuid)
{
  if (meson_uuid_equals(uuid, kOsVolumeUuid)) {
    return "OS";
  }
  if (meson_uuid_equals(uuid, kSystemOsVolumeUuid)) {
    return "SystemOS";
  }
  return nullptr;
}

extern "C" int native_verified_block_volume_device(const char *uuid, dev_t *device, char *path, size_t size)
{
  if (!uuid || !device || !path || size < 6 || strlen(uuid) != 36) {
    return 0;
  }
  const char *expected = meson_window_for_uuid(uuid);
  if (!expected) {
    return 0;
  }
  *device = NODEV;
  path[0] = 0;
  OSDictionary *matching = IOService::serviceMatching("IOMedia");
  OSDictionary *properties = OSDictionary::withCapacity(1);
  OSString *wanted = OSString::withCString(uuid);
  if (!matching || !properties || !wanted) {
    OSSafeReleaseNULL(wanted);
    OSSafeReleaseNULL(properties);
    OSSafeReleaseNULL(matching);
    return 0;
  }
  bool prepared = properties->setObject("UUID", wanted) &&
                  matching->setObject("IOPropertyMatch", properties);
  wanted->release();
  properties->release();
  if (!prepared) {
    matching->release();
    return 0;
  }
  OSIterator *iterator = IOService::getMatchingServices(matching);
  matching->release();
  if (!iterator) {
    return 0;
  }
  bool authenticated = false;
  unsigned matches = 0;
  dev_t candidate = NODEV;
  char candidatePath[64] = {};
  while (OSObject *object = iterator->getNextObject()) {
    IOService *media = OSDynamicCast(IOService, object);
    if (!media) {
      continue;
    }
    if (++matches != 1) {
      authenticated = false;
      break;
    }
    OSString *identity = OSDynamicCast(OSString, media->getProperty("UUID"));
    OSString *name = OSDynamicCast(OSString, media->getProperty(kIOBSDNameKey));
    OSNumber *majorNumber = OSDynamicCast(OSNumber, media->getProperty(kIOBSDMajorKey));
    OSNumber *minorNumber = OSDynamicCast(OSNumber, media->getProperty(kIOBSDMinorKey));
    if (!identity || !meson_uuid_equals(identity->getCStringNoCopy(), uuid) || !name || !majorNumber ||
        !minorNumber || !name->getLength() || name->getLength() >= sizeof(candidatePath) - 6 ||
        name->getLength() >= size - 6 || majorNumber->unsigned64BitValue() > 255 ||
        minorNumber->unsigned64BitValue() > 0xffffff) {
      continue;
    }
    for (IOService *provider = media; provider; provider = provider->getProvider()) {
      MesonMmcBlock *block = OSDynamicCast(MesonMmcBlock, provider);
      if (!block) {
        continue;
      }
      authenticated = block->isOnline() && !strcmp(block->windowLabel(), expected);
      if (authenticated) {
        candidate = static_cast<dev_t>(makedev(majorNumber->unsigned32BitValue(),
                                               minorNumber->unsigned32BitValue()));
        snprintf(candidatePath, sizeof(candidatePath), "/dev/%s", name->getCStringNoCopy());
      }
      break;
    }
  }
  iterator->release();
  if (!authenticated || matches != 1) {
    return 0;
  }
  *device = candidate;
  strlcpy(path, candidatePath, size);
  IOLog("MMC-DIAG: volume device for %s is %s\n", uuid, candidatePath);
  return 1;
}

// The offline OS image cannot satisfy Apple's per-device root seal. Accept the root only
// when it was mounted from one of the read-only target windows this driver published.
extern "C" int native_verified_block_root_authorized(dev_t device)
{
  unsigned root = 0;
  PE_parse_boot_argn("meson-mmc-root", &root, sizeof(root));
  if (!root) {
    IOLog("MMC-DIAG: root authorized check skipped (meson-mmc-root off)\n");
    return 0;
  }
  OSDictionary *matching = IOService::serviceMatching("IOMedia");
  OSDictionary *properties = OSDictionary::withCapacity(2);
  OSNumber *majorNumber = OSNumber::withNumber(static_cast<unsigned>(major(device)), 32);
  OSNumber *minorNumber = OSNumber::withNumber(static_cast<unsigned>(minor(device)), 32);
  if (!matching || !properties || !majorNumber || !minorNumber) {
    OSSafeReleaseNULL(minorNumber);
    OSSafeReleaseNULL(majorNumber);
    OSSafeReleaseNULL(properties);
    OSSafeReleaseNULL(matching);
    return 0;
  }
  bool prepared = properties->setObject(kIOBSDMajorKey, majorNumber) &&
                  properties->setObject(kIOBSDMinorKey, minorNumber) &&
                  matching->setObject("IOPropertyMatch", properties);
  minorNumber->release();
  majorNumber->release();
  properties->release();
  if (!prepared) {
    matching->release();
    return 0;
  }
  OSIterator *iterator = IOService::getMatchingServices(matching);
  matching->release();
  if (!iterator) {
    return 0;
  }
  bool authorized = false;
  unsigned matches = 0;
  while (OSObject *object = iterator->getNextObject()) {
    IOService *media = OSDynamicCast(IOService, object);
    if (!media || ++matches != 1) {
      authorized = false;
      break;
    }
    OSString *identity = OSDynamicCast(OSString, media->getProperty("UUID"));
    const char *expectedWindow = identity ? meson_window_for_uuid(identity->getCStringNoCopy()) : nullptr;
    for (IOService *provider = media; provider; provider = provider->getProvider()) {
      MesonMmcBlock *block = OSDynamicCast(MesonMmcBlock, provider);
      if (block) {
        authorized = block->isTrustedWindow() && block->isOnline() &&
                     (!expectedWindow || !strcmp(block->windowLabel(), expectedWindow));
        break;
      }
    }
  }
  iterator->release();
  IOLog("MMC-DIAG: root authorized dev=%d -> %d\n", (int)device, authorized && matches == 1 ? 1 : 0);
  return authorized && matches == 1;
}

// BOOT_MANIFEST consumer (offline-owner-boot-manifest.patch): issue
// the per-volume digest only when the (device, uuid) pair resolves
// through the registry to the published window the uuid names — the
// same binding discipline as root_authorized. The digest is SHA384
// over the authenticated envelope this driver holds for the window:
// the window's 128-byte SHNGROOT manifest entry (the manifest block
// is SHA256-verified at parse; the entry carries the window's
// recorded content sha256), under a local domain string. Mirrors
// NativeVirtioBlock's authenticatesVolume contract.
extern "C" int native_verified_block_manifest_sha384(dev_t device, const char *uuid, uint8_t digest[48])
{
  if (!digest) {
    return 0;
  }
  bzero(digest, 48);
  int result = 0;
  unsigned root = 0;
  PE_parse_boot_argn("meson-mmc-root", &root, sizeof(root));
  const char *expected = (root && uuid && strlen(uuid) == 36) ? meson_window_for_uuid(uuid) : nullptr;
  int slot = expected ? (!strcmp(expected, "OS") ? 0 : 1) : -1;
  if (slot >= 0 && gWindowEntryValid[slot]) {
    OSDictionary *matching = IOService::serviceMatching("IOMedia");
    OSDictionary *properties = OSDictionary::withCapacity(2);
    OSNumber *majorNumber = OSNumber::withNumber(static_cast<unsigned>(major(device)), 32);
    OSNumber *minorNumber = OSNumber::withNumber(static_cast<unsigned>(minor(device)), 32);
    bool prepared = matching && properties && majorNumber && minorNumber &&
                    properties->setObject(kIOBSDMajorKey, majorNumber) &&
                    properties->setObject(kIOBSDMinorKey, minorNumber) &&
                    matching->setObject("IOPropertyMatch", properties);
    OSSafeReleaseNULL(minorNumber);
    OSSafeReleaseNULL(majorNumber);
    OSSafeReleaseNULL(properties);
    OSIterator *iterator = prepared ? IOService::getMatchingServices(matching) : nullptr;
    OSSafeReleaseNULL(matching);
    if (iterator) {
      unsigned matches = 0;
      bool bound = false;
      while (OSObject *object = iterator->getNextObject()) {
        IOService *media = OSDynamicCast(IOService, object);
        if (!media || ++matches != 1) {
          bound = false;
          break;
        }
        OSString *identity = OSDynamicCast(OSString, media->getProperty("UUID"));
        if (!identity || !meson_uuid_equals(identity->getCStringNoCopy(), uuid)) {
          continue;
        }
        for (IOService *provider = media; provider; provider = provider->getProvider()) {
          MesonMmcBlock *block = OSDynamicCast(MesonMmcBlock, provider);
          if (block) {
            bound = block->isOnline() && !strcmp(block->windowLabel(), expected);
            break;
          }
        }
      }
      iterator->release();
      if (bound && matches == 1) {
        static const char domain[] = "MesonMmc.SHNGROOT.window.v1";
        SHA384_CTX context;
        SHA384_Init(&context);
        SHA384_Update(&context, domain, sizeof(domain));
        SHA384_Update(&context, gWindowEntry[slot], 128);
        SHA384_Final(digest, &context);
        result = 1;
      }
    }
  }
  IOLog("MMC-DIAG: manifest sha384 dev=%d -> %d\n", (int)device, result);
  return result;
}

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
  stageSlot = isRootWindow() ? 0 : (isTrustedWindow() ? 1 : 2);
  online = true;
  registerService();
  IOLog("MMC-DIAG: published window \"%s\" lba=%llu bytes=%llu\n", label,
        (unsigned long long)absoluteLba, (unsigned long long)bytes);
  if (!gBulkPhase) {
    gBulkPhase = true;
    // v1.11.4: the boot snapshot (g[]) plus a live read (live) plus the CPU
    // mask. g[1] bit27 vs live.isen bit27 is the dichotomy that tells
    // "the enable write never landed" from "it landed and was later cleared".
    // v1.11.6: run the write test before sampling, so `live` in this line and
    // every later summary reports the state this test left behind. t0/t1 are
    // the timer-interrupt count immediately before and after the test.
    uint32_t gt[10] = { 0 };
    const uint64_t tmrBefore = mmcTimerInterrupts();
    mmcGicTryEnable(gt);
    const uint64_t tmrAfter = mmcTimerInterrupts();
    IOLog("MMC-DIAG: gic try iidr=%08x ispend0=%08x hppir=%08x "
          "ctl=%02x,%02x,%02x,%02x dctl=%08x igr=%08x ispend1=%08x "
          "t0=%llu t1=%llu\n",
          gt[0], gt[1], gt[2], gt[3], gt[4], gt[5], gt[6],
          gt[7], gt[8], gt[9],
          (unsigned long long)tmrBefore, (unsigned long long)tmrAfter);
    const MmcGicLive bootLive = mmcGicLive();
    const uint32_t bootDaif = mmcDaif();
    const uint32_t bootCtl = mmcCntvCtl();
    IOLog("MMC-DIAG: bulk phase begin (per-command diagnostics off) "
          "abs=%llu cntv=%llu tval=%u tmr=%llu tl=%u "
          "daif=%02x ctl=%u "
          "g=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x "
          "live=%08x,%02x,%02x lk=%u\n",
          (unsigned long long)mach_absolute_time(),
          (unsigned long long)mmcRawCntvct(), mmcRawTval(),
          (unsigned long long)mmcTimerInterrupts(), mmcTimerProbeLinked(),
          bootDaif, bootCtl,
          mmcGicBoot(0), mmcGicBoot(1), mmcGicBoot(2), mmcGicBoot(3),
          mmcGicBoot(4), mmcGicBoot(5), mmcGicBoot(6), mmcGicBoot(7),
          bootLive.isen, bootLive.pmr, bootLive.ctlr, bootLive.ok);
    // v1.11.3: the heartbeat thread stays off by default. b23 proved its
    // first IOSleep(5000) never returns, so arming it only parks another
    // thread on a wakeup that may not exist; the probes on the summary
    // line carry this round. meson-mmc-wd=1 re-arms it for a deliberate
    // A/B against the same card image.
    unsigned wdArm = 0;
    PE_parse_boot_argn("meson-mmc-wd", &wdArm, sizeof(wdArm));
    if (wdArm == 1 && !gWatchdogStarted) {
      gWatchdogStarted = true;
      thread_t wdThread = nullptr;
      if (kernel_thread_start(watchdogThread, nullptr, &wdThread) ==
          KERN_SUCCESS) {
        thread_deallocate(wdThread);
      } else {
        IOLog("MMC-DIAG: watchdog thread start failed\n");
      }
    } else if (wdArm == 0) {
      IOLog("MMC-DIAG: watchdog thread not armed (meson-mmc-wd=0)\n");
    }
  }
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
  stageSet(stageSlot, kStageLockWait, block, static_cast<uint32_t>(count));
  IOLockLock(windowLock);
  while (done < count) {
    uint32_t n = static_cast<uint32_t>(count - done);
    if (n > kDmaBlocks) {
      n = kDmaBlocks;
    }
    if (n > kMaxCmdBlocks) {
      // 512 would truncate to 0 in the 9-bit CMD_CFG LENGTH
      // field (notes/55); the bounce buffer stays 512 blocks.
      n = kMaxCmdBlocks;
    }
    IOLockLock(gControllerLock);
    stageSet(stageSlot, kStagePrepare, block + done, n);
    if (gDmaDesc->prepare(kIODirectionIn) != kIOReturnSuccess) {
      IOLockUnlock(gControllerLock);
      result = kIOReturnIOError;
      break;
    }
    cacheCleanBeforeDma(n * kBlockSize);
    uint32_t resp = 0, status = 0;
    stageSet(stageSlot, kStageSend, block + done, n);
    bool ok = sendCommand(n == 1 ? 17 : 18,
                          static_cast<uint32_t>(absoluteLba + block + done),
                          kRespR1, n, &resp, &status);
    gDmaDesc->complete(kIODirectionIn);
    cacheInvalidateAfterDma(n * kBlockSize);
    if (ok && !(resp & kR1ErrorMask) && n > 1) {
      // Success-path CMD12, same discipline as readBlocks.
      stageSet(stageSlot, kStageCmd12, block + done, n);
      uint32_t r12 = 0, s12 = 0;
      sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
    }
    IOLockUnlock(gControllerLock);
    if (!ok || (resp & kR1ErrorMask)) {
      IOLog("MMC-DIAG: window \"%s\" read block=%llu n=%u failed status=0x%x resp=0x%x\n",
            label, (unsigned long long)(block + done), n, status, resp);
      if (n > 1) {
        uint32_t r12 = 0, s12 = 0;
        stageSet(stageSlot, kStageCmd12, block + done, n);
        IOLockLock(gControllerLock);
        sendCommand(12, 0, kRespR1b, 0, &r12, &s12);
        IOLockUnlock(gControllerLock);
      }
      result = kIOReturnIOError;
      break;
    }
    gBulkReads++;
    gBulkBlocks += n;
    if ((gBulkReads % 1024) == 0) {
      // v1.11.2: piggyback both windows' live stage codes on the
      // summary line, so the last summary before a stall names the
      // stage the in-flight chunk had entered even if the watchdog
      // thread never prints.
      // v1.11.3: the timer probes ride this line. It already prints every
      // 1024 reads and needs no timer to fire, so a round of it is a time
      // series of abs/cntv/tval/tmr with zero dependence on the wakeup
      // path under investigation.
      // v1.11.4: daif/ctl/live/id/ph/ipi/spiu ride the same line. Each
      // sample is self-contained, so the last line before a stall already
      // answers "was the handler ever entered" and "was PPI 27 left enabled".
      const MmcGicLive live = mmcGicLive();
      IOLog("MMC-DIAG: bulk reads=%llu blocks=%llu w0s=%u w1s=%u "
            "abs=%llu cntv=%llu tval=%u tmr=%llu tl=%u "
            "daif=%02x ctl=%u b=%08x,%08x live=%08x,%02x,%02x lk=%u "
            "id=%u ph=%u ipi=%llu spiu=%llu g2=%u q=%u h=%u\n",
            (unsigned long long)gBulkReads, (unsigned long long)gBulkBlocks,
            gStageRec[0].stage, gStageRec[1].stage,
            (unsigned long long)mach_absolute_time(),
            (unsigned long long)mmcRawCntvct(), mmcRawTval(),
            (unsigned long long)mmcTimerInterrupts(), mmcTimerProbeLinked(),
            mmcDaif(), mmcCntvCtl(),
            mmcGicBoot(0), mmcGicBoot(1),
            live.isen, live.pmr, live.ctlr, live.ok,
            mmcIrqId(), mmcIrqPhase(),
            (unsigned long long)mmcIpi(), (unsigned long long)mmcSpiUnhandled(),
            mmcGicFamily(), mmcQuiesceCalls(), mmcHaltCalls());
    }
    IOByteCount chunkBytes = static_cast<IOByteCount>(n) * kBlockSize;
    stageSet(stageSlot, kStageWriteBytes, block + done, n);
    if (buffer->writeBytes(done * kBlockSize, gDmaVirt, chunkBytes) != chunkBytes) {
      result = kIOReturnIOError;
      break;
    }
    gLastChunkDoneAbs = mach_absolute_time();
    done += n;
  }
  IOLockUnlock(windowLock);
  stageSet(stageSlot, kStageIdle, 0, 0);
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
  IOLog("MMC-DIAG: snapshot clock=0x%x cfg=0x%x status=0x%x irqen=0x%x start=0x%x\n",
        read32(fBase, SD_EMMC_CLOCK), read32(fBase, SD_EMMC_CFG),
        read32(fBase, SD_EMMC_STATUS), read32(fBase, SD_EMMC_IRQ_EN),
        read32(fBase, SD_EMMC_START));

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
  gDiagVerbose = (mode != 0);
  IOLog("MMC-DIAG: dma ready phys=0x%llx bytes=%u\n",
        (unsigned long long)gDmaPhys, kDmaBytes);

  if (mode == 1) {
    // Passive probe: one CMD17 against LBA0 at the inherited state.
    // Only START/STATUS/CMD_CFG/CMD_DAT/CMD_RSP/CMD_ARG are written.
    uint32_t resp = 0, status = 0;
    IOLog("MMC-DIAG: passive preparing\n");
    if (gDmaDesc->prepare(kIODirectionIn) != kIOReturnSuccess) {
      IOLog("MMC-DIAG: passive probe prepare failed\n");
      return true;
    }
    IOLog("MMC-DIAG: passive issuing CMD17 lba0\n");
    bool ok = sendCommand(17, 0, kRespR1, 1, &resp, &status);
    gDmaDesc->complete(kIODirectionIn);
    IOLog("MMC-DIAG: passive CMD17 ok=%u status=0x%x resp=0x%x first16=%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x%02x sig510=%02x%02x\n",
          ok ? 1 : 0, status, resp, gDmaVirt[0], gDmaVirt[1], gDmaVirt[2],
          gDmaVirt[3], gDmaVirt[4], gDmaVirt[5], gDmaVirt[6], gDmaVirt[7],
          gDmaVirt[8], gDmaVirt[9], gDmaVirt[10], gDmaVirt[11], gDmaVirt[12],
          gDmaVirt[13], gDmaVirt[14], gDmaVirt[15], gDmaVirt[510], gDmaVirt[511]);
    return true;
  }

  uint8_t *scratch = static_cast<uint8_t *>(IOMalloc(kScratchBytes));
  if (!scratch) {
    return false;
  }
  MmcLayout *layout = static_cast<MmcLayout *>(IOMalloc(sizeof(MmcLayout)));
  // Warm path first: the bootloader already identified the card
  // and left it selected in transfer state (mode 1 proved CMD17
  // at the inherited state, E0076/F0061), and layout reads only
  // need CMD17/18. Cold init is the fallback, not the default.
  bool parsed = false;
  if (layout) {
    parsed = findLayout(layout, scratch) && layout->manifestStatus == 0;
    if (parsed) {
      gCardBlocks = layout->diskBlocks;
      gCardReady = true;
      IOLog("MMC-DIAG: warm layout ok blocks=%llu (inherited state)\n",
            (unsigned long long)gCardBlocks);
    }
  }
  if (!parsed) {
    IOLog("MMC-DIAG: warm layout unusable, cold init\n");
    if (!initCard()) {
      IOLog("MMC-DIAG: card init failed\n");
      if (layout) {
        IOFree(layout, sizeof(MmcLayout));
      }
      IOFree(scratch, kScratchBytes);
      return false;
    }
    bool read2 = layout && findLayout(layout, scratch);
    if (!read2 || layout->manifestStatus != 0) {
      IOLog("MMC-DIAG: layout unusable read=%u manifestStatus=%u\n",
            read2 ? 1 : 0, read2 ? layout->manifestStatus : 99);
      if (layout) {
        IOFree(layout, sizeof(MmcLayout));
      }
      IOFree(scratch, kScratchBytes);
      return false;
    }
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
    IOFree(scratch, kScratchBytes);
    return true;
  }

  if (!buildPublicationPlan(layout)) {
    IOLog("MMC-DIAG: root windows require distinct OS and SystemOS\n");
    IOFree(layout, sizeof(MmcLayout));
    IOFree(scratch, kScratchBytes);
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
      IOFree(scratch, kScratchBytes);
      return false;
    }
    gPendingDevice[index] = device;
  }
  IOFree(layout, sizeof(MmcLayout));
  IOFree(scratch, kScratchBytes);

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
