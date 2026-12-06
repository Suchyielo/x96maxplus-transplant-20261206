# Agent instructions

## Responsibility

Maintain the Meson SM1 SD/eMMC host block driver for XNU
(x96maxplus first). Read-only transport for the UniXNU userdata
root windows.

## Required reading

1. This repository's README and the transplant project's
   notes/46 (WP12c design) and notes/47 (this driver's design).
2. The reference implementations this driver mirrors:
   NativeEmmc (structure, publication, boot-arg gating),
   ShengUfs RootLayout.h / RootPublication.h (manifest rules,
   publication order), U-Boot meson_gx_mmc.c/.h (host registers
   and transfer model). Copies live in the transplant project's
   work/wp12c/refs/.
3. Read the relevant implementation and its build entry point
   before editing.

## Rules

- Read-only: never issue a write or erase command.
- Keep the controller operations in this component; keep device
  configuration (register base, boot-arg policy) in the device
  repository and CONFIG_XNU_MESONMMC_* defaults.
- Diagnostics stay behind the MMC-DIAG prefix and the meson-mmc
  boot-arg modes; mode 0 (no argument) must stay inert.

## Build and verification

Run `build-arm-driver.py MesonMmc` from the resolved build tree
after kernel preparation. Report host build results and hardware
observations separately, with the device and OS profile.
