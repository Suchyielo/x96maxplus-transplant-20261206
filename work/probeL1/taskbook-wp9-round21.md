# WP9 第二十一轮任务书：MesonMmc v1.8 同步 + WP12c-3 阶段 1 接线 + kernel16 构建

## 一、同步 MesonMmc v1.8（先验后换）
- 同步前构建树里的 MesonMmc.cpp 必须是 v1.7.1：sha256 `84c1f5bfba5398936aa55c82b0cd0cf9514ebfa3fde6b9d4a281f731417fea52`，不符即停手报告。
- 备份为 `MesonMmc.cpp.r21`，再用 `D:\caogao\wp9\MesonMmc-v1.8.cpp` 覆盖。
- 同步后自检（六项全过才继续）：sha256 = `7a07b32a18bd65aa576e0a727b206581b3566ae1eb1d460dda3353ad3f9ff47f`；`IODelay(` = 0；`IOLog("MMC-DIAG` = 72；`flush_dcache64` = 3；`kScratchBytes` = 8；`extern "C" int native_verified_block` = 2。

## 二、设备仓库两处接线（锚点插入，改后自验）
1. `configs/x96maxplus_defconfig`：在 `CONFIG_XNU_NATIVE_MESON_MMC=y` 一行之后插入两行：
   ```
   CONFIG_XNU_OWNER_ROOT_AUDIT=y
   CONFIG_XNU_OWNER_ROOT_TRUST=y
   ```
   自验：全文件 `OWNER_ROOT` 计数 = 2。
2. `board.toml`：在文件末尾追加（若已有 `[root]` 节则停手报告）：
   ```toml
   [root]
   os_volume_uuid = "04769D26-2CA0-4825-B443-E2E5F88300F2"
   systemos_volume_uuid = "8846FE78-2910-4297-AF97-D59BB6F8FC16"
   os_image_sha256 = "e5634d04a8ac35f024845f583394e0a35deb26a04cb0c00286a8674e25a9a4f2"
   systemos_image_sha256 = "b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f"
   ```
   自验：四行值逐字在位。

## 三、构建（与第二十轮相同的四步）
- 四步 rc 必须全 0；任一步失败停手，保留完整日志，不要自行改源码。

## 四、验收门（全过才归档）
- 补丁数 64；status 12/83；组件 0 error。
- libMesonMmc.a 的 MMC-DIAG 字符串 = 72。
- kernel16：51,134,464 B，sha256 与 kernel15（`6341e9fc…231d`）不同；json 的 candidate_sha256 与 macho 逐字合。
- strings 四项：`= MesonMmc` = 1、`= NativeRamBlock` = 1、MMC-DIAG = 72、**`native_owner_root_checkpoint` ≥ 1**（证明 AUDIT 真编入 bsd_init）、**`native_verified_block_root_authorized` ≥ 1**（证明钩子真链入）。后两项任一为 0 即停手报告，不要归档。

## 五、归档与报告
- 归档 `kernel16-prelinked.macho` / `kernel16-prelinked.json` 到 `D:\caogao\wp9\`（与 out 产物 cmp 逐字节合）。
- 报告追加到 `wp9-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 本轮不写卡、不上盒。
