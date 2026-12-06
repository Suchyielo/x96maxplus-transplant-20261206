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
Diagnostics are `MMC-DIAG:` IOLog lines. Since v1.9, once windows
are published the data path goes quiet (per-command chatter and the
per-chunk read-ok line are replaced by a periodic bulk counter
summary); layout, publication, hook and failure prints stay on.
b12 had measured the verbose data path capping bulk reads near
1 MB/s at 115200 baud.

v1.11 adds a stall watchdog (transplant notes/77/78): per-window
stage records inside `doAsyncReadWrite` (lock wait, prepare, send,
CMD12, writeBytes) plus a kernel thread printing one `MMC-DIAG: wd`
heartbeat line every ~5 s with completion counters, the last
completed chunk's age, each window's in-flight stage/age/block,
and the controller STATUS/START snapshot. Diagnostics only; the
transfer path is unchanged.

v1.10 adds the third owner hook,
`native_verified_block_manifest_sha384` (BOOT_MANIFEST consumer):
the verified SHNGROOT manifest entries are retained at layout
parse, and the hook issues a per-volume SHA384 over the window's
128-byte manifest entry once the (device, uuid) pair resolves to
the published window it names.

Design: transplant project notes/47. Wiring: catalog entry
`MesonMmc`, device-repo `local.toml` source override, defconfig
`CONFIG_XNU_NATIVE_MESON_MMC=y`, and the device patch
`meson-mmc-personality.patch` (KernelConfigTables personality,
gated on XNU_NATIVE_MESON_MMC).
