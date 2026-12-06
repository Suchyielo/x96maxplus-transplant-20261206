# 探针 L1b-b10 任务书（kernel15 / MesonMmc v1.7.1：FNV 与发布终点）

## 材料（已在 lingling，远端哈希已验）
- `D:\caogao\wp9\card-L1b-k15.img.gz`：sha256 `3e6c51e7ad0a9742a87f3ca3508cb1e68db6ed3eb3fe043f882962cfe530be5f`
- 解压得 `card-L1b-k15.img`：134,217,728 B，sha256 `2afbd145e3cd1a8ebf3baa69f748bf1ce4d32260719797fca4f7df8399c99deb`

## 背景与本启判据
kernel15 = v1.7.1：只修了 b9 暴露的 FNV scratch 溢出（32 KiB → 64 KiB），打印集与 v1.7 相同。标准参数 `-v serial=3 debug=0x14e meson-mmc=3`。b9 已证暖布局全程走通，本启预期同路走完并补齐终点：

1. **身份门**：`read lba=1 n=1 ok resp=…` 与 `layout uncached head=`（EFI PART）出现，且 `warm layout ok` 复现。
2. **FNV 终点**（b9 缺失项）：两行窗头 FNV 必须出现且值对：
   - `window "SystemOS" head fnv1a64=0x9e214734ed86fa25`
   - `window "OS" head fnv1a64=0xa42386302b3fcc0d`
3. **发布终点**：两行 `published window`（SystemOS 先、OS 后）。
4. **终点**：桩根 panic（`rootvp not authenticated`）。

1–4 全中 = **L1b 通过、WP12c-1 mode 3 真机定级**。任一缺失照实报告，日志交回判读。

## 写卡纪律（同前）
- 目标盘按序列号 `121220160204` 认 Disk 2（Mass Storage Device / USB / 非系统盘），不符即停。
- 整卡写入后全量回读 sha256 与 .img 逐字合（READBACK_MATCH=YES），记录 mbr_sig / gpt_sig。

## 启动与采集
- 串口 COM5 被动采集（零发送，DTR/RTS 关），盒子仅蓝色 USB 3.0 口供电。
- 一启；120 秒静默即停。唯一例外：U-Boot 的 SD 识别失败回落 eMMC 进 Android 时，允许断电重上一次。
- 不做回滚采集；结束拔卡。

## 归档与报告
- 归档 `probeL1b10.log`、`probeL1b10-meta.txt`、`l1b10-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
