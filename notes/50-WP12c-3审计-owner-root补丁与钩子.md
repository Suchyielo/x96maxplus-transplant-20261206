# notes/50 WP12c-3 审计：owner-root 补丁与驱动钩子

> 用途：WP12c-3（内核侧根认证 + SystemOS 挂载）开工前的选型
> 审计。读物：构建树 patches/xnu 的 8 个 owner/root 补丁全文
> （675 行）、arch 系列与 common.config、NativeEmmc.cpp 的
> 钩子实现（904/985 行起）、kits/VerifiedRoot README 与
> alioth 设备记录。2026-12-01 晚 Muse 本地读完。
> 结论先行：**补丁已全部随 arch 系列进入我们的内核**（kernel6
> 起就在），缺的只是 defconfig 旗标与 MesonMmc 侧的两个钩子；
> notes/46 §6「逐个补丁对版本核」的未核项就此大半销账。

## 1. 补丁清单（arch 系列 33/37–42/56 行，全构建共用）

| 补丁 | 改哪里 | 守卫宏 | 作用 |
|---|---|---|---|
| null-root-media | IOService::setRootMedia | 无（无条件） | root 为空时不 assert，容忍无根媒体阶段 |
| offline-owner-root-crypto-probe | bsd_init.c | XNU_VERIFIED_ROOT_PROBE + 启动参数 offline-owner-root-check | 调 native_verified_root_probe()（VerifiedRoot 套件提供，非驱动） |
| offline-owner-root-binding-audit | bsd_init.c 根认证点 | XNU_OWNER_ROOT_AUDIT（记录）+ XNU_OWNER_ROOT_TRUST（放行） | **正是 K5 panic 的那一行**：Apple 认证失败时，若挂载为只读且驱动钩子授权，则 TRUST 下不 panic |
| offline-owner-boot-manifest | IOKitBSDInit.cpp | XNU_OWNER_BOOT_MANIFEST（仅 DEVELOPMENT/DEBUG） | 用钩子算根/缓存卷 SHA-384 并向 /chosen 发布 boot-manifest-hash（不覆盖既有 Apple 身份） |
| offline-owner-cache-carrier | vm_unix.c 共享缓存校验 | XNU_OWNER_CACHE_CARRIER && !CONFIG_CSR | dyld 共享缓存可来自 Cryptex 卷：以两个硬编码 UUID + 双钩子核验根/缓存设备后放行 |
| offline-owner-systemos-mount | kern_exec.c load_init_program 前 | XNU_OWNER_CACHE_MOUNT（+STARTUP/UNION_SYSTEMOS 子项） | 把缓存卷（默认 UUID 8846FE78-…）以 APFS 只读挂到 /private/preboot（或 union 到 /），再启 launchd |
| offline-owner-z-air-init | kern_exec.c | XNU_NATIVE_AIR_INIT（调试仪器） | 与根链无关，WP12c 不用 |
| zzyc-owner-skip-launch-constraints | mac_process.c | 启动参数 no-lc（无编译宏） | 跳过 launch constraint 检查；已在内核，靠参数开关 |

## 2. 驱动侧义务（extern "C" 钩子，内核补丁调用）

NativeEmmc 在驱动内实现且仅实现两个（同 iPadOS 17.7.11
真机已证的那套）：
- `int native_verified_block_volume_device(const char *uuid,
  dev_t *device, char *path, size_t size)`：按 UUID 在 IOMedia
  中找恰好一个匹配、且 provider 链含自家在线窗口块设备、
  窗口标签合预期者，返回其 dev_t 与 /dev 路径。
- `int native_verified_block_root_authorized(dev_t device)`：
  以 dev_t 反查 IOMedia，provider 链含自家窗口才授权；
  NativeEmmc 另以启动参数 native-emmc-root 为总开关。
第三个钩子 `native_verified_block_manifest_sha384(dev_t,
const char *, uint8_t[48])` 仅 BOOT_MANIFEST 需要，NativeEmmc
未实现（应由 VerifiedRoot 套件侧提供）——WP12c-3 首阶段
不开 BOOT_MANIFEST 即不需要。

## 3. 旗标与分阶段启用（WP12c-3 的形状）

- alioth 定版 defconfig：CONFIG_XNU_NATIVE_UFS=y +
  CONFIG_XNU_VERIFIED_ROOT_PROBE=y + CONFIG_XNU_OWNER_ROOT_
  AUDIT=y + CONFIG_XNU_OWNER_ROOT_TRUST=y（设备记录原文）。
- 但 VERIFIED_ROOT_PROBE 背后是整套所有者签名块策略工作流
  （RSA-3072 密钥、build-owner-*-policy.py 签块表、
  libVerifiedRootProbe.a 等归档的生产链，alioth 记录有全
  流程）——那是 ShengUfs 发布根的策略要求，**不是 bsd_init
  根认证放行的必要条件**：放行只依赖 AUDIT+TRUST + 驱动钩子
  （NativeEmmc 路径为证）。故 WP12c-3 分阶段：
  阶段一（过根认证）：defconfig 加 AUDIT+TRUST；MesonMmc 加
  两钩子（照 NativeEmmc 语义，窗口标签 OS、总开关用
  meson-mmc 启动参数族）；其余旗标不开。
  阶段二（SystemOS 上场）：加 OWNER_CACHE_MOUNT（挂缓存卷
  到 /private/preboot）；CARRIER/BOOT_MANIFEST 按 launchd/
  dyld 的实际报错再决定。
- cache-carrier 与 systemos-mount 里硬编码的两个 UUID
  （根 04769D26-2CA0-4825-B443-E2E5F88300F2、缓存
  8846FE78-2910-4297-AF97-D59BB6F8FC16）**已实测就是我方
  iPad7,1 IPSW 的卷 UUID**（E0068：APSB 直读，两值逐字节
  互证）——补丁默认值对我方镜像直接可用，阶段二开
  CACHE_MOUNT/CARRIER 时无需改值。
- 接线提醒（照 notes/48 的图）：开旗标时同步核对基线脚本
  的归档块——VERIFIED_ROOT_ARCHIVE 的门是基线脚本里的
  OWNER_ROOT_PROBE 变量，其来源（xnu_env 翻译名对位）在
  启用 PROBE 前必须先追清；阶段一不开 PROBE 不受影响。

## 4. 还未核

- NativeEmmc 的 iPadOS 构建是否同时开了 VERIFIED_ROOT_PROBE
  （refs 里未见其 defconfig；不影响阶段一选型）。
- OWNER_CACHE_MOUNT 的 mount_data 布局（0x150 字节 APFS 参数）
  在我方 SystemOS 窗口上是否原样可用（补丁注释称已对原始
  APFS 合格化；真机验证时见分晓）。
- /chosen/system-volume-auth-blob（root_hash）与本路径的
  关系：本审计的补丁链不引用它，阶段一按不需要处理，
  若真机在更早阶段卡根哈希再回头查（notes/46 §6 遗留项
  据此收窄为「大概率不需要，待真机证伪」）。
