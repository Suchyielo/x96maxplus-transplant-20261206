# WP9 第二十一轮 b 本：基线守护修正 + 只重跑 build kernel

## 背景（Muse 已定案，E0094）
第二十一轮的同步与接线已完成，不要重做。本轮只改一处基线脚本守护：两道 owner-root 守护增列 `XNU_NATIVE_MESON_MMC` 为合格存储（理由：MesonMmc 的窗口由 SHA-256 验证的 SHNGROOT 清单发布、钩子沿 provider 链回绑挂载设备——正是守护要求的 mounted-media binding + verified block storage）。**不要**改走 SOURCE_STORAGE 或 VERIFIED_ROOT_PROBE：前者会静默摘除 RamBlock，后者 TRUST 守护不认且缺归档。

## 一、前置核对（任一不符即停手报告）
- 构建树 MesonMmc.cpp sha256 = `7a07b32a18bd65aa576e0a727b206581b3566ae1eb1d460dda3353ad3f9ff47f`（v1.8）。
- defconfig `OWNER_ROOT` 计数 = 2；board.toml 有 `[root]` 节且四行在位。
- 基线脚本 `build-xnu-4k-baseline.sh` 当前 sha256 必须 = `df0a4ee5183e35473256ded8ee842e657766b18817a20d7e95953ba4ffeb0e7b`。

## 二、基线修正（先备份，后两处精确替换）
- 备份脚本为同目录 `build-xnu-4k-baseline.sh.r21bak`。
- 替换 1（AUDIT 守护）：把
  ```
  if [ "$OWNER_ROOT_AUDIT" = 1 ] && [ "$OWNER_ROOT_PROBE" != 1 ] && [ "${XNU_SOURCE_STORAGE:-0}" != 1 ]; then
  ```
  替换为
  ```
  # x96maxplus (WP12c-3 stage 1, notes/59): MesonMmc is this board's verified
  # block storage -- windows are published only from a SHA-256-verified
  # SHNGROOT manifest and the audit hook binds the mounted device back to
  # the labeled window through the provider chain, so it qualifies
  # alongside the probe and source storage for the audit, and alongside
  # virtio-block and source storage for trust.
  if [ "$OWNER_ROOT_AUDIT" = 1 ] && [ "$OWNER_ROOT_PROBE" != 1 ] && [ "${XNU_SOURCE_STORAGE:-0}" != 1 ] && [ "${XNU_NATIVE_MESON_MMC:-0}" != 1 ]; then
  ```
- 替换 2（TRUST 守护）：把
  ```
  { [ "${XNU_NATIVE_VIRTIO_BLOCK:-0}" != 1 ] && [ "${XNU_SOURCE_STORAGE:-0}" != 1 ]; }; }; then
  ```
  替换为
  ```
  { [ "${XNU_NATIVE_VIRTIO_BLOCK:-0}" != 1 ] && [ "${XNU_SOURCE_STORAGE:-0}" != 1 ] && [ "${XNU_NATIVE_MESON_MMC:-0}" != 1 ]; }; }; then
  ```
- 改后自检（全过才构建）：脚本 sha256 = `446e5b99f5300bbc6110c0e83430c9d674f80272748dd4b00aeeeabfa0866589`；`bash -n` 无输出（语法过）。

## 三、构建
- 只重跑 `build kernel` 一步（defconfig / tree / status 第二十一轮已过，不要重跑）。rc 必须 0；失败停手保留完整日志。

## 四、验收门（全过才归档）
- 组件 0 error；libMesonMmc.a 的 MMC-DIAG = 72。
- kernel16：51,134,464 B，sha256 与 kernel15（`6341e9fc…231d`）不同；json 的 candidate_sha256 与 macho 逐字合。
- strings 五项：`= MesonMmc` = 1、**`= NativeRamBlock` = 1**（绊线：证明 RamBlock 未被摘除）、MMC-DIAG = 72、`native_owner_root_checkpoint` ≥ 1、`native_verified_block_root_authorized` ≥ 1。任一不合即停手报告，不要归档。

## 五、归档与报告
- 归档 `kernel16-prelinked.macho` / `kernel16-prelinked.json` 到 `D:\caogao\wp9\`（与 out 产物 cmp 逐字节合）。
- 报告追加到 `wp9-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 本轮不写卡、不上盒。
