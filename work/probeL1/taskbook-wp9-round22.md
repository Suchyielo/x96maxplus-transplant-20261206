# WP9 第二十二轮：WP12c-3 阶段 2（CACHE_MOUNT + CACHE_STARTUP → kernel17）

## 背景
b11 已定级阶段 1（E0098/F0069）：真根挂载、root authorized -> 1，推进到 launchd/libignition 后止于 preboot 点火（SystemOS 缓存未挂载）。本轮开阶段 2：把 SystemOS 缓存挂到 /private/preboot 并让 dyld 选缓存。设计依据 notes/63。MesonMmc 不动（v1.8 钩子已含 volume_device）；基线脚本不动（守护已扫：CACHE_MOUNT 要求 TRUST=1，已满足；本轮不开 UNION/BOOT_MANIFEST/DATA_MOUNT/CRYPTEX_FILES）。

## 一、defconfig 追加两行
- 文件 `configs/x96maxplus_defconfig`：在 `CONFIG_XNU_OWNER_ROOT_TRUST=y`（第 18 行）之后插入两行：
  ```
  CONFIG_XNU_OWNER_CACHE_MOUNT=y
  CONFIG_XNU_OWNER_CACHE_STARTUP=y
  ```
- 自检：`OWNER_CACHE` 计数 = 2；`OWNER_ROOT` 计数仍 = 2；文件中不得出现 `UNION_SYSTEMOS` / `DATA_MOUNT` / `BOOT_MANIFEST` 行。任一不符停手报告。
- 树内 MesonMmc.cpp 仍应为 v1.8（`7a07b32a…f47f`），基线脚本仍为 `446e5b99…6589`；不符停手报告。

## 二、构建（四步，rc 全 0）
defconfig、tree、status、build kernel，照历轮。失败停手保留完整日志。

## 三、验收门（全过才归档）
- 补丁 64；status 12/83；组件 compile.log 0 B、error 0；libMesonMmc.a 的 MMC-DIAG = 72。
- kernel17：sha256 与 kernel16（`aa4347e5…2f6a`）不同；大小 ≤ 54,908,928 B（记实测值）；json 的 candidate_sha256 与 macho 逐字合、candidate_bytes 与 macho 大小合。
- strings 八项：`= MesonMmc` = 1、`= NativeRamBlock` = 1、MMC-DIAG = 72、`native_owner_root_checkpoint` ≥ 1、`native_verified_block_root_authorized` ≥ 1、**`native_owner_cache_checkpoint` ≥ 1**、**`native_owner_cache_prepare` ≥ 1**、**`DYLD_SHARED_CACHE_DIR=/private/preboot` ≥ 1**。任一不合即停手报告，不要归档。

## 四、归档与报告
- 归档 `kernel17-prelinked.macho` / `kernel17-prelinked.json` 到 `D:\caogao\wp9\`（与 out 产物 cmp 逐字节合）。
- 报告追加到 `wp9-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 本轮不写卡、不上盒。
