# WP9 第十二轮任务书：补 MesonMmc personality 编译旗标 + kernel8

> L1a 结果：GPT 卡写卡/回读/启动链全过、kernel7 与启动参数
> 无误、内核走到 K5 桩根终点，但 MesonMmc 驱动从未启动
> （MMC-DIAG 0 条）。根因（agent 定位、Muse 本地复核）：
> personality 补丁已把条目写进 KernelConfigTables.cpp，但
> 条目被 `#if defined(XNU_NATIVE_MESON_MMC)` 守卫，而基线
> 脚本的 PERSONALITY_CFLAGS 只给 AES/VirtioBlock/RamBlock/
> UFS/VirtioConsole 传 -D，MesonMmc 的 -D 缺失，条目被编译
> 掉（内核里无 `= MesonMmc` 匹配串，RamBlock 的在）。
> 本轮只补这 3 行，余皆不动；编完先验 personality 串在位，
> 再谈重新上机（L1 套件由 Muse 换 kernel8 后重发）。

## 1. 补旗标（两处实体：检出层 + tree 层）

目标文件 `scripts/build-xnu-4k-baseline.sh`（两处）：
- 改前 sha256 应等于（11e 后的现值）：
  `14d1033163fe7040f4afeadbafa34e55e8f083bc1c0abdf16dd56bf2688c0935`
  不等即停手报告。
- 各备份一份（后缀 `.r12`）。
- 在每个文件中，于锚点行
  `NATIVE_VIRTIO_CONSOLE=${XNU_NATIVE_VIRTIO_CONSOLE:-0}`
  （应只出现一次）**之前**插入下面 3 行（一字不改）：
  ```
  if [ "${XNU_NATIVE_MESON_MMC:-0}" = 1 ]; then
    PERSONALITY_CFLAGS="$PERSONALITY_CFLAGS -DXNU_NATIVE_MESON_MMC=1"
  fi
  ```
- 验证：与 `.r12` 备份 diff 应只有这 3 行新增（+3/-0，
  单个 hunk，位置在 UFS 的 PERSONALITY 块之后）；两处改后
  sha256 应同为 Muse 预算值：
  `9f42d82eace2496b6ddfc6fa9e365c7926a32b0592e0045856d2257cc1a8b591`
  （该值由 Muse 在与贵机改前文件逐字节相同的镜像上施加
  11e+本轮两处编辑算得；不一致即停手报告并附实际 diff。）

## 2. 全量构建

照第十一轮四步：defconfig / tree / status / build kernel
（日志前缀 r12；tree 后 grep 复核 tree 层基线脚本三处
MesonMmc 改动都在：88 行名单属 build-arm-driver.py 不在此
文件——本文件应含 PERSONALITY 块与 force_load 块各一处）。
产物改名 `kernel8-prelinked.macho` / `kernel8-prelinked.json`
放 `D:\caogao\wp9\`——仅当 §3 验收门全过才改名。

**日志保全（通用条款）**：任何一步 rc≠0，停手报告前先把
该步完整日志原样拷到 `D:\caogao\wp9\`；build kernel 步内
失败另拷该次 `build/meson-mmc/compile.log` 为
`component-MesonMmc-r12-full.log`。

## 3. 验收门

- 四步 rc 全 0；status 含 MesonMmc 且为 local；补丁总数 64；
- kernel.macho sha256 ≠ kernel7 的
  `3f1a634511cb74b26d24aaaaa968a625ac0fefabe398020dfca6076eb9ef22f2`，
  确切字节数 + sha256 必须报告；
- **personality 门（本轮关键）**：strings 在 kernel.macho 中
  找到 `= MesonMmc`（报告计数，预期 ≥1；对照 `= NativeRamBlock`
  应同样在位）；`MMC-DIAG` 计数 45、`MesonMmc` 计数 ≥141
  （报告实测）；
- prelink.log 无 `Missing prelink dependency`，全文照录；
- kernel8 json sha256 一并报告。

## 4. 报告（wp9-说明.txt 追加「第十二轮」）

- 两处基线脚本改前/改后 sha256 与 diff 结果；
- 四步 rc、补丁数、§3 全部实测值；
- 异常即停手报告，不改其他代码/脚本、不重试、不上机。
