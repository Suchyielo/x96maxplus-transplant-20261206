# 探针 L1b-b8 任务书（kernel13 / MesonMmc v1.6 首启）

## 材料（已在 lingling，远端哈希已验）
- `D:\caogao\wp9\card-L1b-k13.img.gz`：10,691,235 B，sha256 `841089542cc055f7b1dd38f8019ad4ba300773a971bc819b7eb09779534fb4c4`
- 解压得 `card-L1b-k13.img`：134,217,728 B，sha256 `5934624b13180938827368bf13c4f70c8f87abf03096854f723dac2a482700c6`

## 本启的内核与判读背景
- kernel13 = MesonMmc **v1.6**：IODelay 全部换成自旋 spinPause（settle/CMD0 后/ACMD41 三处）、CMD18 成功后补 CMD12、findLayout 整体重试 ≤3 次（新增打印 `layout attempt %u failed, retrying`）、窗口读分块上限 511。
- 启动参数是标准式 `-v serial=3 debug=0x14e meson-mmc=3`，**没有** b7arg 的 armcpu-idle-latency-us——本启验的是 v1.6 靠自己能不能走通。
- 身份门：`poll settled` 出现即同时证明（a）卡里是 v1.6（v1.5.2 无 latency 参数时必挂在 poll exit 后，b6 已证），（b）自旋延时修复真机生效。若 120 秒内 settled 不出现且日志停在 poll exit，停手报告，不要重试。

## 写卡纪律（同前）
- 目标盘按序列号 `121220160204` 认 Disk 2（Mass Storage Device / USB / 非系统盘），不符即停。
- 整卡写入后全量回读 sha256，必须与 .img 哈希逐字合（READBACK_MATCH=YES），并记录 mbr_sig / gpt_sig。

## 启动与采集
- 串口 COM5 被动采集（零发送，DTR/RTS 关），盒子仅蓝色 USB 3.0 口供电。
- 一启；120 秒静默即停。唯一例外：若 U-Boot 的 SD 识别失败回落 eMMC 进了 Android（老毛病），允许断电重上一次。
- 不做回滚采集；结束拔卡。

## 判读树（按日志事实逐项记）
1. settled 出现 → 延时修复自足性证实，继续看下面。
2. 暖布局：出现 `layout attempt … retrying` 说明重试已介入，记最终结果。
   - `warm layout ok` → 核两窗头 FNV：SystemOS `0x9e214734ed86fa25`、OS `0xa42386302b3fcc0d`；再核两行 `published window`（SystemOS 先、OS 后）；终点应为桩根 panic（rootvp not authenticated）。全中 = **L1b 通过、WP12c-1 mode 3 真机定级**。
   - 重试用尽仍失败 → 把每次尝试的 head 转储与 CRC 行全量保留，停手等我方 v1.7（条目 CMD17 循环读）。
3. 暖路失败转冷路：记 CMD8 这次过不过（v1.6 冷路 CFG 写值与 v1.5.2 相同；若仍卡 CMD8，是 CFG 假设的又一佐证，如实记即可）。
4. 任何环节 120 秒静默 → 停手保日志。

## 归档与报告
- 归档 `probeL1b8.log`、`probeL1b8-meta.txt`、`l1b8-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
