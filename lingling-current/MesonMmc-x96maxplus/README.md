# MesonMmc (Amlogic SM1 SD_EMMC)

Native XNU block storage driver for the Amlogic SM1 (S905X3) SD/eMMC
host controller. First target: the x96maxplus TF (SD) slot
(sd_emmc_b @ 0xFFE05000). Read-only.

The driver maps the controller, identifies the SD card, finds the
GPT partition named `userdata`, validates its SHNGROOT manifest and
publishes each window (SystemOS first, OS last) as an
IOBlockStorageDevice, following the ecosystem's native transports
(NativeEmmc, ShengUfs) and U-Boot's meson_gx_mmc host model.

Behaviour is gated by the `meson-mmc` boot argument: 1 = passive
probe, 2 = init + layout parse (log only), 3 = publish windows.
Diagnostics are `MMC-DIAG:` IOLog lines.

Design: transplant project notes/47. Wiring: catalog entry
`MesonMmc`, device-repo `local.toml` source override, defconfig
`CONFIG_XNU_NATIVE_MESON_MMC=y`, and the device patch
`meson-mmc-personality.patch` (KernelConfigTables personality,
gated on XNU_NATIVE_MESON_MMC).
