# WP9 第十三轮任务书：给 KernelConfigTables 补旗标变更失效戳

背景：第十二轮脚本改动正确（改后哈希与 Muse 预算逐字合），但
XNU 的 make 不追踪 CFLAGS 变化——KernelConfigTables.cpo 是旧
旗标编的存量对象（其 .cpo.json 记录的 defines 只有
XNU_NATIVE_PAN/AES/RAM_BLOCK，Muse 已验原件），未被重编，
故 kernel 与 kernel7 逐字节同。基线脚本对 IOUserClient.cpo、
IOKitBSDInit.cpo、bsd_init.o 都设有「戳」机制（旗标组合变化
即删对象重编），唯独 KernelConfigTables.cpo 漏了。本轮补上，
一次治本：本轮构建即自动删旧对象重编，以后 PERSONALITY_CFLAGS
再变也不会重演。

## 改动（两处脚本实体同改：checkout 与 tree）

1. 改前 sha256 必须 =
   `9f42d82eace2496b6ddfc6fa9e365c7926a32b0592e0045856d2257cc1a8b591`，
   不符停手报告。备份后缀 `.r13`。
2. 锚点（全文唯一一行）：
   `EXTRA_MAKE_ARGS+=("KernelConfigTables.cpo_CFLAGS_ADD=$PERSONALITY_CFLAGS")`
   在其后插入以下 5 行（原文照抄，注意引号与反斜杠）：

```
PERSONALITY_STAMP=$ROOT/build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/.personality-mode
if [ "$(cat "$PERSONALITY_STAMP" 2>/dev/null || echo none)" != "$PERSONALITY_CFLAGS" ]; then
  rm -f "$ROOT/build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/KernelConfigTables.cpo"
  printf '%s\n' "$PERSONALITY_CFLAGS" > "$PERSONALITY_STAMP"
fi
```

3. diff 必须单 hunk **+5/-0**；改后 sha256 必须 =
   `df0a4ee5183e35473256ded8ee842e657766b18817a20d7e95953ba4ffeb0e7b`
   （Muse 预算，其镜像已由 11e/12 两轮哈希逐级复现验证），
   不符停手报告。

## 构建

照常四步（defconfig / tree / status / build kernel）。tree 后
复核：tree 实体的基线脚本含 `.personality-mode` 块 1 处、
第十二轮的 PERSONALITY 块与 11e 的 force_load 块各 1 处。

## 验收门（全过才可改名 kernel8）

1. 四步 rc 全 0；补丁总数 64；status 行 12 / 行 83 同前。
2. **戳已生成**：`build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/.personality-mode`
   （tree 根下）存在，且内容含 `XNU_NATIVE_MESON_MMC=1`。
3. **重编证据**：新的 `KernelConfigTables.cpo.json`（位于
   `build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/`）
   的 defines 含 `XNU_NATIVE_MESON_MMC=1`；该文件另存一份为
   `KernelConfigTables.cpo-r13.json` 放 `D:\caogao\wp9\`。
4. kernel.macho：sha256 **≠** `3f1a634511cb74b26d24aaaaa968a625ac0fefabe398020dfca6076eb9ef22f2`（kernel7），
   报告实际大小 + sha256；strings：`= MesonMmc` ≥ 1、
   `= NativeRamBlock` = 1、MMC-DIAG = 45、MesonMmc ≥ 141。
5. prelink 无 Missing；kernel json 报告大小 + sha256。

全过 → 改名 `kernel8-prelinked.macho` / `kernel8-prelinked.json`
归档 `D:\caogao\wp9\`。任一门不过 → 停手报告，不重试、不改
其他代码；按日志保全条款：失败步的完整日志先拷入
`D:\caogao\wp9\`，kernel 步失败时另拷 compile.log 为
`component-MesonMmc-r13-full.log`。

本轮不做设备工作：盒子不上电，串口/SD 不动。
报告追加 `wp9-说明.txt`（保持前段逐字节不变）。
