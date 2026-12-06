# 补充件（应 lingling 接手 agent 2026-12-04 索取整理）

## A. 组件接线六处 + stamp 规则（compact 摘要全文，即 HANDOVER §7 所引）

新 XNU 组件必须在以下**全部**消费者处接线（notes/48，轮 12–13 后修订）：

1. 构建树 `components.toml` 目录条目。
2. 设备仓：board.toml include + archives；local.toml `[[source]]`
   覆盖；defconfig `CONFIG_XNU_<NAME>=y`（kernel.py 的 `xnu_env()`
   把 CONFIG_XNU_* 泛化为 XNU_* 环境变量）。
3. Personality 补丁打入 iokit/KernelConfigTables.cpp，守卫
   `#if defined(XNU_<NAME>) && XNU_<NAME>`，经设备补丁系列施加。
4. `build-arm-driver.py` 硬编码清单：存储类组件必须进那个
   获得 `-I build/storage-abi/include` 的元组。
5. `build-xnu-4k-baseline.sh` **两处**：PERSONALITY_CFLAGS 块
   追加 `-DXNU_<NAME>=1`；KERNEL_EXTRA_ARCHIVES 的
   `-Wl,-force_load` 块。
6. 验收门必须分别覆盖每个消费者的可观测产物：
   编过 ≠ 链上 ≠ 有 personality。

**Stamp 规则**：XNU 的 make 不追踪 CFLAGS 变化；构建前必须确认
消费对象在基准脚本里有 stamp/rm 失效处理。现有 stamps：
`.owner-root-probe-mode` → bsd_init.o；`.owner-boot-manifest-mode`
→ IOKitBSDInit.cpo + kern_exec.o；`.owner-cache-mode`、
`.owner-union-systemos-mode`、`.owner-data-mount-mode` → kern_exec.o；
`.owner-cache-carrier-mode` → vm_unix.o。
**注意**：`.owner-data-mount-mode` stamp 不含 DATA UUID 本身——
将来只改 UUID 不会失效 kern_exec.o；`owner-data-volume.h` 是
内容比对单独重写的（notes/71 附记）。

**旗标守卫事实（全部扫过）**：AUDIT/TRUST 接受
`XNU_NATIVE_MESON_MMC`（r21 基准脚本修正）；CACHE_MOUNT 需
TRUST ✓；CACHE_STARTUP 需 CACHE_MOUNT ✓；CARRIER 需
CACHE_STARTUP ✓；BOOT_MANIFEST 需 CACHE_STARTUP ✓；
DATA_MOUNT 需 BOOT_MANIFEST ✓。

**基准脚本哈希谱系**： pristine `490e362d…e6ac5` → … →
r21 守卫修正后 `446e5b99f5300bbc6110c0e83430c9d674f80272748dd4b00aeeeabfa0866589`
（耐久镜像 `work/wp9-build/mirror/build-xnu-4k-baseline.r21.sh`；
lingling 源仓与树内两份均为此哈希，R26 时验，R28 报告复验一致）。

## B. 内核归档清单（VM 侧原件实测，macho）

| 内核 | 字节 | sha256 |
| --- | --- | --- |
| kernel16 | 51,150,848 | `aa4347e5fd0030c22767cfbdcdb3d0caca902012ac84ce7ae9fc81a859fc2f6a` |
| kernel17 | 51,150,848 | `b2bcd95c8598fd6b2e2bec2afb4ddb0a5454103c38b18a3364ab5e72a89d924c` |
| kernel18 | 51,154,944 | `c4c9f374778d7b81a5268b5beb3d95c9299fa1a72be7a8df94ce360046c8c7c5` |
| kernel19 | 51,154,944 | `b345653cbb039f5774a4eaf06e9a1aa603fe92555711a617c8069e28d422dfb7` |
| kernel20 | 51,154,944 | `0f03f09f23c8359599b7ac7f8420252661db96f19ac949693e92480c9b345bea` |
| kernel21 | 51,163,136 | `4175bb0e580aebcf1b28058acbdeea4ec3af52de9f7174992d77052452b92c65` |
| kernel22 | 51,163,136 | `1e3ce766b3d742db6113548e4fb23c53168428c1f58944bd2139ee44d7fe8aa3` |
| kernel23 | 51,163,136 | `df379cd932f040459a7717375543a03f7a4031137c32c5003d62a0e75c497d8a` |

各轮 json 与 macho 同目录（`work/probeL1/kernelN/`）；
json 约 17,324,423 B。谱系含义：k16=v1.8+AUDIT/TRUST，
k17=+CACHE_MOUNT/STARTUP，k18=v1.9，k19=+CARRIER，
k20=+BOOT_MANIFEST，k21=+DATA_MOUNT，k22=v1.11.1 看门狗，
k23=v1.11.2 三判别。

## C. MesonMmc 版本存档清单（VM 侧 `work/mesonmmc-versions/`）

实存文件：v1.10（55,850 B / `d04f390781c26094…`）、
v1.11（59,722 B / `cdfe558d94b2bc25…`）、
v1.11.1（59,876 B / `790ead2698cad5cc…`）、
v1.11.2（60,699 B / `a031cab59195b645…`）。
更早版本只有记录哈希、无存档文件：v1.7.1 `84c1f5bf…`、
v1.8 `7a07b32a…`、v1.9 `4ba037ab…`（据项目记录）。

## D. 路径更正（agent 现场核出，2026-12-04）

`wp9-说明.txt` 在 `D:\caogao\` 根目录，不在 `wp9\` 子目录
（HANDOVER §9.2 已更正）。`probeL1-说明.txt` 的所在目录
agent 未特别指出，按原记录 `D:\caogao\wp9\`，标未核。
