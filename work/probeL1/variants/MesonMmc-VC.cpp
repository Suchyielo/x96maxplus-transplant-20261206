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

bool MesonMmc::start(IOService *provider)
{
  if (!IOService::start(provider)) {
    return false;
  }
  IOLog("MMC-DIAG: minimal variant start\n");
  return true;
}
