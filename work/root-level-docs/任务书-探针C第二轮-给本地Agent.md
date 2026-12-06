# 任务书：探针 C 第二轮（FV HOB 修复验证）——给本地 Agent

日期：2026-11-30。执行方：lingling 本地 Agent。指令方：Muse（经老板批准后执行）。

背景一句：第一轮固件已在真机跑通 SEC 内存初始化，止步于 `SEC: FV decompressed (Not Found)`；根因已定案（平台 PEI 桩漏发 FV HOB），修复已在 Muse 本机实施并验证。本轮只换一处：PlatformPeiLib 两个文件 + 随之重构建的 uxboot.img。

总纪律（与历次相同）：不改源码/参数；串口只接收不发送；不写 eMMC/CE_FLASH、不改 env、不用 fastboot；回滚 = 拔卡；裸板通电窗口按下文控制。

## 第一部分：确认构建（WSL2，~/uefi-x96maxplus）

1. 核对覆盖包：`D:\caogao\wp1-build\uefi-x96maxplus-overlay-v6.zip`，27,383 B，sha256 `33e5cd8dcb5393a1c978e2fd23949daecd2a7fbf165662887bbcb9d9502cb79c`。不符即停并报告。
2. `unzip -o` 覆盖到 `~/uefi-x96maxplus`（24 个条目；相对 v5 只有 PlatformPeiLib 的 .c/.inf 内容变化）。
3. 构建（环境变量同历次）：
   ```
   export UNIXNU_ROOT=~/UniXNU
   export CLANGPDB_AARCH64_PREFIX=aarch64-linux-gnu-
   python3 build_uefi.py -d x96maxplus -r DEBUG 2>&1 | tee /mnt/d/caogao/wp1-build/build-probec2-r1.log
   ```
4. 清点：`SILICIUM_UEFI.fd` 应为 **8,388,608 B**、`Mu-x96maxplus.img` 应为 **282,624 B**。失败则回传日志、不进入第二部分。

## 第二部分：探针 C 第二轮上机

套件包：`D:\caogao\uxprobec\uxprobec2-sdcard.zip`（295,216 B，sha256 `3342b211949bede9e4fe23910148a123e9bb360e8b043b026491432746a8cd73`）。**卡上 uxboot.img 用套件包里这一份**（Muse 已校验构建），不用第一部分本地构建产物替换。

1. 卡准备：先把卡上当前文件集（探针 C 第一轮的四件）备份到 `D:\caogao\uxprobec\backup-probec-r1\`；再解压新套件 4 文件到卡根，逐个核 md5：cfgload `55eac14fb9284fa201f570247b5dc5ef`、uxcfg2 `8934170de2d480d456de77dc0ad118e1`、uxdtb.img `b3d56cc0c9603ee3d9dcde5f1e5dc7cc`、**uxboot.img `b620a1cd192af201a8e6476773f5b99d`**（只有这一件与第一轮不同）。不格式化卡（除非损坏且经老板同意）。
2. 串口只接收采集 150 秒，日志 `D:\caogao\serial-20261130-probec2.log`；插卡上电，总时长约 2 分钟内、窗口结束即断电。
3. 预期判读（不作成功预设）：前段与第一轮相同（BL/U-Boot/cfgload/bootm/SEC 横幅与 MMU/HOB 行），关键分界是 `SEC: FV decompressed (Success)` 字样，其后应出现 DxeCore 加载与 DXE 驱动的调试输出、BDS 消息；BDS 找不到启动设备而停住属预期终点。无论停在哪一行，完整日志带回并注明最后 5 行原文。
4. 回滚验证：拔卡上电确认 LOS 正常启动，记录结果。

## 回传清单

- build-probec2-r1.log、产物清点（字节 + md5）。
- serial-20261130-probec2.log、卡文件 md5 核对记录、回滚结果、执行说明（含任何偏差）。
