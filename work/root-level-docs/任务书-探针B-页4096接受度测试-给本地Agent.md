# 任务书：探针 B —— pagesize 4096 接受度测试（SD 卡 cfgload 链）

发给：运行在老板电脑（lingling，Windows 11）上的 AI agent
日期：2026-11-29
一句话：Muse 已在主机侧备好全部文件（见附件 zip），你只负责备卡、插卡上电、抓串口、换文件再跑一遍。**全程不需要在盒子上发任何命令**（不进提示符、不发回车），启动链会自己走 SD 卡脚本。

## 1. 要回答的问题与原理

第 1 层设计的最后一个未定项：本机 U-Boot 2015.01 的 bootm 能否接受 **page_size = 4096** 的 Android 镜像（UniXNU 工具链的默认打包参数；本机已证的镜像都是页 2048）。

方法：一个只会做一件事的最小 AArch64 stub（带 ARM64 头、被 bootm 跳入后向串口打印 `UXSTUB-OK` 和它收到的 FDT 地址、然后自旋；不写任何介质、不碰其他外设）。同一个 stub 打成两个镜像，**唯一差别是 page_size**：

- 第 1 遍（对照组）：页 2048——参数全部已证，预期必成；它若失败，说明问题在卡/链/stub，不许进行第 2 遍。
- 第 2 遍（实验组）：页 4096——出同样的打印即“接受”，bootm 报错/无打印即“不接受”。

交付通道是设计定案的 SD 卡 cfgload 链：`bootcmd` 里 bootfromsd 排在 eMMC 之前，卡上第一个 FAT 分区的 `cfgload` 会被自动 autoscr，我方 stage2（uxcfg2）把 uxdtb.img 装到 0x1000000、uxboot.img 装到 0x1080000 并 `bootm`。**bootm 若失败返回，启动流会自动回落到 eMMC 的 LineageOS**；拔卡即完全恢复现状。全程零 eMMC 写入。

## 2. 物料（附件 `uxprobeB-sdcard.zip`，先解压到 `D:\caogao\uxprobeB\` 并逐个核对 md5）

| 文件 | 字节 | md5 |
| --- | --- | --- |
| cfgload | 278 | 57e6fb7038e5ced60de99115ac919bef |
| uxcfg2 | 343 | 240452020551793c4f716b6189a69d17 |
| uxdtb.img | 94,504 | b3d56cc0c9603ee3d9dcde5f1e5dc7cc |
| uxboot-p2048.img | 6,144 | 9fe3283b32b4e850cd73c7f317b27292 |
| uxboot-p4096.img | 12,288 | 0463dae856bdaf1301b4f2958278d5e6 |

## 3. 备卡（需要一张备用 TF 卡）

- 用一张**备用 microSD/TF 卡**（插盒子的 TF 槽）。卡的第一个分区须为 FAT32（MBR 分区表）。**若卡需要格式化或重新分区，先停下来向老板确认这张卡可以清空**——不要擅自格式化任何卡。
- 卡根目录放 4 个文件：`cfgload`、`uxcfg2`、`uxdtb.img`、`uxboot.img`。其中 `uxboot.img` 是**每遍一份的拷贝**：第 1 遍用 `uxboot-p2048.img` 改名拷贝为 `uxboot.img`；第 2 遍换成 `uxboot-p4096.img` 的改名拷贝。
- 每遍上卡后，在 PC 上对卡上的 4 个文件再算一次 md5 并记录（`uxboot.img` 应与当遍源文件一致）。

## 4. 每一遍的步骤

1. 串口 COM5（CH340，115200 8N1）开始记录（纯接收即可）。日志分开命名：`D:\caogao\serial-20261129-probeB-p2048.log` / `-p4096.log`，meta 同前。
2. 断电状态下把卡插入盒子 TF 槽。
3. 上电（DC 或公对公线 USB 供电均可，USB 供电已证可完整启动内核，本测试更轻）。**不要发任何字符**，让启动链自己走。
4. 盯串口，预期顺序（第 1 遍）：
   - `=== UX SD STAGE1 ... ===`、`ux stage2 loaded`
   - `=== UX STAGE2 ===`、`ux dtb ok`、`ux image ok`
   - bootm 的输出（Booting Android Image / Uncompressing Kernel Image / Loading Ramdisk / Loading Device Tree / Starting kernel）
   - **`UXSTUB-OK layer1-handoff`**、**`FDT=0x........`**、**`UXSTUB-DONE spinning`**
5. 看到 `UXSTUB-DONE` 后等约 10 秒（确认无后续输出），断电收尾。本遍总通电控制在 2 分钟内（stub 在 WFI 自旋，之后 SoC 无温控管理，别拖长）。
6. 第 2 遍：断电后拔卡回 PC，把 `uxboot.img` 换成 p4096 的拷贝（核对 md5），重复 1–5。

异常处置：

- **第 1 遍连 `UX SD STAGE1` 横幅都没有**：卡没被读到（分区/格式/接触问题）或启动没走 SD 路径——断电，把完整日志（含它随后是否正常进了 LOS）交回，**不要做第 2 遍**，等老板和 Muse 判读。
- **第 1 遍有横幅但没等到 stub 打印**（例如 bootm 报错、或 `UX BOOTM RETURNED` 后 LOS 启动）：同样停，交日志，不做第 2 遍。
- **第 2 遍 bootm 报错或回落 LOS**：这正是“4096 不被接受”的预期失败形态，记录 bootm 的原文输出；一旦确认失败形态成立（看到 bootm 报错行、或 LOS 的 cfgload 横幅/内核启动出现），即可断电，不必等 Android 完全启动。

## 5. 禁止事项

- 不发回车/空格/Ctrl+C，不进 U-Boot 提示符，不发任何 U-Boot 命令（本任务与探针 A 不同，纯自动链）。
- 不写 eMMC、不动 CE_FLASH、不改 env；PC 侧不装任何软件/驱动。
- 不改 zip 里任何文件的内容；卡上只许按第 3 节放文件与换 `uxboot.img`。
- 3.3V 不接（UART 保持现状）。

## 6. 交付物

1. 两遍的**原始串口日志**（分开文件，+ meta），未删改。
2. **简短说明**：每遍卡上 4 文件的 md5 核对结果；每遍走到的最远阶段（横幅/stage2/bootm/stub 打印）；stub 打印的 `FDT=0x` 值（原文抄录）；第 2 遍若失败，bootm 的报错原文；每遍通电时长与发热情况；卡的来源（哪张卡、是否经老板确认清空/格式化）。

## 7. 判读参考（正式分析由老板和 Muse 做）

- 两遍都出现 `UXSTUB-OK` → 页 4096 被接受，设备配置沿用 UniXNU 默认 4096；且整条 SD cfgload 第 1 层链（脚本→bootm→非 Linux 载荷→x0 传 FDT）首次全线实证。
- 仅第 1 遍成功 → 页 4096 被拒，设备配置定页 2048（设计上只是一个参数，无其他影响）。
- 第 1 遍失败 → 与页大小无关的问题，按日志定位（卡/链/stub 依次排查）。
