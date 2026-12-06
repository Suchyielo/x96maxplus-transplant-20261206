# WP9 第 11e 轮任务书：给 MesonMmc 补链接块 + kernel7 构建

> 11d 结果：组件本身已编过（rc=0、审计通过、compile.log 空），
> 但内核链接没拉入 libMesonMmc.a，产物与 kernel6 逐字节相同。
> 链条已由 Muse 在本地追完（scripts/unixnu/kernel.py 的
> xnu_env 把 defconfig 的每个 CONFIG_XNU_* 泛化翻译为 XNU_*
> 环境变量——所以 CONFIG_XNU_NATIVE_MESON_MMC=y 实际已变成
> XNU_NATIVE_MESON_MMC=1 传入基线脚本，缺的只是基线脚本里
> 消费它的 if 块）。build-xnu-4k-baseline.sh 对每个组件都有
> 一段硬编码的 -Wl,-force_load 块（UFS/ArmCpu/RamBlock 等），
> MesonMmc 没有。本轮只补这一块，源码与既有改动一概不动。

## 1. 补链接块（两处实体：检出层 + tree 层）

目标文件 `scripts/build-xnu-4k-baseline.sh`（两处）：
- 改前先验 sha256，应等于
  `490e362dd26283584d98bdded562b4b7060b1f941afe1cf23e833176816e6ac5`
  （Muse 镜像值）；不等即停手报告（说明底本不同，
  插入文本需 Muse 按实际底本重出）。
- 各备份一份（后缀 `.r11e`）。
- 在每个文件中，于这一行**之前**插入下面 6 行（一字不改，
  含行首两个空格缩进）：
  ```
    if [ "${XNU_NATIVE_MESON_MMC:-0}" = 1 ]; then
      MESON_MMC_ARCHIVE=$ROOT/build/meson-mmc/libMesonMmc.a
      test -f "$MESON_MMC_ARCHIVE"
      KERNEL_EXTRA_ARCHIVES="$KERNEL_EXTRA_ARCHIVES -Wl,-force_load,$MESON_MMC_ARCHIVE"
      KERNEL_ARCHIVE_DEPENDENCIES="$KERNEL_ARCHIVE_DEPENDENCIES $MESON_MMC_ARCHIVE"
    fi
  ```
  锚点行：`  if [ "${XNU_NATIVE_ADRENO:-0}" = 1 ]; then`
  （该行在文件中应只出现一次；出现多次即停手报告。）
- 验证：与 `.r11e` 备份 diff 应只有这 6 行新增（+6/-0，
  单个 hunk）；两处改后哈希应相同（报告值）。

## 2. 全量构建

照第十一轮四步：defconfig / tree / status / build kernel
（日志前缀 r11e；tree 后 grep 复核：tree 层基线脚本含
`XNU_NATIVE_MESON_MMC` 块、build-arm-driver.py 两处既有
改动仍在）。
产物改名 `kernel7-prelinked.macho` / `kernel7-prelinked.json`
放 `D:\caogao\wp9\`——**仅当 §3 验收门全过才改名**；
不过则保留原名并报告（11d 的处置正确，勿制造假产物）。

**日志保全（通用条款）**：任何一步 rc≠0，停手报告前先把
该步完整日志原样拷到 `D:\caogao\wp9\`；build kernel 步内
失败另拷该次 `build/meson-mmc/compile.log` 为
`component-MesonMmc-r11e-full.log`。

## 3. 验收门

- 四步 rc 全 0；status 含 MesonMmc 且为 local；补丁总数 64；
- **kernel.macho 的 sha256 ≠ kernel6 的
  `5bdfafda5c7aecf1892d7bfda95e3bb5163b58e9a3df68d67339a2db92a548b6`**，
  且确切字节数 + sha256 必须报告（预期比 kernel6 大一截）；
- **strings 门（对 kernel.macho 本体）**：`MMC-DIAG` 计数
  应与 libMesonMmc.a 的计数一致（11d 实测归档为 45，报告
  两边实测值）；`MesonMmc` 计数 > 0（归档为 204）；
- prelink.log 无 `Missing prelink dependency`，全文照录；
- kernel7 json 的 sha256 一并报告。

## 4. 报告（wp9-说明.txt 追加「第 11e 轮」）

- 两处基线脚本改前/改后 sha256 与 diff 结果；
- 四步 rc、补丁数、§3 全部实测值；
- 异常即停手报告，不改其他代码/脚本、不重试。
