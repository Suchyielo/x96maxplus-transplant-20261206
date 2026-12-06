# 任务书：WP2–WP4 确认构建 + 探针 C（阶段 1 验收）——给本地 Agent

日期：2026-11-30。执行方：lingling 本地 Agent。指令方：Muse（经老板转发批准后执行）。

总纪律（与历次相同）：
- 不改任何源码/补丁/构建参数；构建只用下方指定命令；失败如实回传全文日志，不自行排障改文件。
- 上机部分：串口**只接收、不发送任何字符**；不写 eMMC/CE_FLASH、不改 U-Boot 环境、不用 fastboot；回滚 = 拔卡。
- 盒子无内核温控的裸板时段（U-Boot/固件阶段）保持短时：本轮上电窗口按下文执行，异常发热立即断电并记录。

## 第一部分：确认构建（WSL2，~/uefi-x96maxplus）

1. 核对覆盖包：`D:\caogao\wp1-build\uefi-x96maxplus-overlay-v5.zip`，26,935 B，sha256 `dd23b357ea7cb74701d4fe5b19247fb7067467c62a71ab29b76f60c4ff3c4725`。不符即停并报告。
2. `unzip -o` 覆盖到 `~/uefi-x96maxplus`（24 个条目：WP2 的内存图/串口/板级 SEC 库、WP4 的 toml 修正、DSC 接线）。
3. 构建（与历次相同的环境变量）：
   ```
   export UNIXNU_ROOT=~/UniXNU
   export CLANGPDB_AARCH64_PREFIX=aarch64-linux-gnu-
   python3 build_uefi.py -d x96maxplus -r DEBUG 2>&1 | tee /mnt/d/caogao/wp1-build/build-wp234-r1.log
   ```
4. 清点产物并记录：`SILICIUM_UEFI.fd` 应为 **8,388,608 B**；`Mu-x96maxplus.img` 应为 **282,624 B**（尺寸为验收口径；md5 因构建机差异仅记录参考）。构建失败则本轮到此为止、回传日志，不进入第二部分。

## 第二部分：探针 C 上机（阶段 1 验收门：串口出现固件输出）

套件包：`D:\caogao\uxprobec\uxprobec-sdcard.zip`（295,185 B，sha256 `082417e1248398cc96f979984f246cb62b97b97dd59b9b631ab5d39334b7b25f`），内含 4 个文件。**卡上的 uxboot.img 用套件包里的这一份（Muse 已全套校验的构建），不要用第一部分本地构建的产物替换**——保持单一变量。

1. 卡准备（沿用历次 TF 卡与流程）：
   - 先把卡上现有文件集（WP0.5 探针集）整卡根目录备份到 `D:\caogao\uxprobec\backup-wp05\`；
   - 解压套件 4 文件到卡根目录，逐个核对 md5：cfgload `55eac14fb9284fa201f570247b5dc5ef`、uxcfg2 `8934170de2d480d456de77dc0ad118e1`、uxdtb.img `b3d56cc0c9603ee3d9dcde5f1e5dc7cc`、uxboot.img `3bd217ddbfea2f28310a2cbfb9dd31f0`。任一不符即停并报告；本轮不格式化卡（除非文件系统已损坏且经老板同意，同探针 B 先例）。
2. 串口采集：用历次的只接收采集方式（serial-passive 模式，零字节发送），窗口 150 秒，日志写 `D:\caogao\serial-20261130-probec.log`。接线与参数同历次（CH340、COM5 以设备管理器实际为准、115200 8N1、只接 3 线）。
3. 插卡上电，完整记录 150 秒。预期（供判读、不作成功预设）：先是与历次相同的 BL/U-Boot/cfgload 输出，然后 bootm 解压并跳入固件——若一切正常，串口将出现固件自身的输出（DEBUG 构建的 SEC 版本行、内存图与 DXE 驱动的调试输出、BDS 消息）；固件没有看门狗喂狗与温控，**上电总时长控制在约 2 分钟内**，日志窗口结束即断电。
4. 回滚验证：拔卡再上电，确认 LineageOS 正常启动（`sys.boot_completed=1` 或见 Android 桌面），记录结果。
5. 无论成败：回传串口日志全文 + 执行说明（每步实际所见、任何偏差与异常，包括 bootm 报错原文、固件输出停在哪一行）。

## 回传清单

- 第一部分：build-wp234-r1.log、产物清点（FD/img 路径、字节、md5）。
- 第二部分：serial-20261130-probec.log、卡文件 md5 核对记录、回滚验证结果、执行说明。
