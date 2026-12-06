# 探针 L1b-b9 任务书（kernel14 / MesonMmc v1.7 首启）

## 材料（已在 lingling，远端哈希已验）
- `D:\caogao\wp9\card-L1b-k14.img.gz`：sha256 `05892c33db70e408ac207faaaedc51f6dcb9fe95af0ffadb9011a44ac8d3dc85`
- 解压得 `card-L1b-k14.img`：134,217,728 B，sha256 `6a6c63369a50b95f6d3038b0a204647d6e198e86c7ad046edf2156e8ceb91625`

## 本启要回答的三个问题（按序判读）
kernel14 = MesonMmc v1.7（缓存维护 flush_dcache64 + 禁缓存回读诊断 + 单块编码对齐主线 + 冷路 400 kHz 识别时钟）。标准参数 `-v serial=3 debug=0x14e meson-mmc=3`。

1. **身份门**：v1.7 的标志打印是 `layout uncached head=` 与 `read lba=… ok resp=…`（冷路还有 `init: clock set 400k`）。三者全无 = 内核不对，停手报告。
2. **HA/HB 定案**（第一笔暖 CMD17 后）：对照 `layout uncached head=` 与缓存路径的 `layout head=`：
   - uncached 头是 `45 46 49 20 50 41 52 54`（"EFI PART"）而缓存头是全零 → **HA（缓存陈旧）定案**；
   - 两边都是 EFI PART → flush 已治愈缓存路径，与 HA 相容（按治愈定案）；
   - 两边都全零 → HA 否、HB（DMA 未写）升强，照常走完本启即可，判读在我方。
3. **暖布局 / 冷路**：
   - `warm layout ok` → 核两窗头 FNV（SystemOS `0x9e214734ed86fa25`、OS `0xa42386302b3fcc0d`）、两行 `published window`（SystemOS 先、OS 后）、终点桩根 panic。全中 = **L1b 通过、WP12c-1 mode 3 真机定级**。
   - 暖路仍失败转冷路 → 看 `init: cmd8 ok` 是否出现（400 kHz 识别修复的判据）；冷路走通后的布局判读同上。

## 写卡纪律（同前）
- 目标盘按序列号 `121220160204` 认 Disk 2（Mass Storage Device / USB / 非系统盘），不符即停。
- 整卡写入后全量回读 sha256 与 .img 逐字合（READBACK_MATCH=YES），记录 mbr_sig / gpt_sig。

## 启动与采集
- 串口 COM5 被动采集（零发送，DTR/RTS 关），盒子仅蓝色 USB 3.0 口供电。
- 一启；120 秒静默即停。唯一例外：U-Boot 的 SD 识别失败回落 eMMC 进 Android 时，允许断电重上一次。
- 不做回滚采集；结束拔卡。

## 归档与报告
- 归档 `probeL1b9.log`、`probeL1b9-meta.txt`、`l1b9-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
