# 任务书 · WP0.5 探针（入口异常级确认性测量）— 给本地 agent

- 日期：2026-11-29。发自：Muse（好运来）。执行：老板电脑 lingling 上的本地 agent（串口与上机操作，与探针 B 同一分工）。
- 目的：给移植项目补一条**确认性事实**——这台盒子的 U-Boot `bootm` 把控制权交给载荷时，CPU 处于哪个异常级（EL）、栈指针选的是哪一组（SPSel）。WP0 研读已实证 Mu-Silicium 的 SEC 核心对 EL1/EL2 都能处理（E0029），所以本探针**不卡任何后续工作**，纯粹是把设计假设换成实测记录。流程与探针 B 完全同构（同一张 SD 卡、同一条 cfgload 链、同一个串口），只是载荷换成会多打印两行状态的 uxstub2。

## 1. 套件与校验

文件：`uxwp05-sdcard.zip`（26,227 B），sha256 `bd6f912892cb55210097b386a161c8492f195a5199e5dce07c769dd65a9d8cc6`。内含 4 个上卡文件 + 1 个说明：

| 文件 | 字节 | md5 |
| --- | --- | --- |
| cfgload | 286 | 55eac14fb9284fa201f570247b5dc5ef |
| uxcfg2 | 351 | 8934170de2d480d456de77dc0ad118e1 |
| uxdtb.img | 94,504 | b3d56cc0c9603ee3d9dcde5f1e5dc7cc |
| uxboot.img | 12,288 | fee90db41192179d91280de800f70467 |

说明：cfgload/uxcfg2 的数据段与探针 B 上机实证过的修正版**逐字节一致**（Muse 已主机侧比对）；uxboot.img 为 Android 头 v0、页 4096，kernel 段 gzip 解开与载荷 uxstub2.bin 逐字节一致（已回读验证）。解压后逐个核对 md5，不符停下报告。

## 2. 上卡

用探针 B 的同一张 TF 卡（29.1 GB，首分区 512 MB FAT32）。把卡根目录现有的探针 B 四件（cfgload/uxcfg2/uxdtb.img/uxboot*.img）先备份到 `D:\caogao\uxwp05\backup-probeB\`，再把本套件四件放进卡根目录。**不格式化、不动分区**（探针 B 时已处理过卡的稳定性问题，现状能用就不要再动它）。

## 3. 执行（与探针 B 同规程）

1. 串口接线不变（CH340，当前 COM5，115200 8N1，只接 GND/TX/RX 三线，**绝不接 3.3V**）；采集脚本用**只接收模式**（参照探针 B 的 serial-passive 做法），**不向盒子发送任何字符**。
2. 插卡、裸板置于绝缘面，上电开始采集，窗口约 60 秒。
3. 预期串口出现（地址可能不同，属正常）：
   ```
   UXSTUB2-OK wp05-entry-state
   FDT=0x000000001ffe5000
   EL=<一位数字> SPSEL=<一位数字>
   ELRAW=0x00000000000000xx
   UXSTUB2-DONE spinning
   ```
4. 看到 DONE 行后即可**断电收工**（载荷在 WFI 自旋，不会自己退出；U-Boot 阶段无温控，全程上电尽量控制在 2 分钟内）。
5. 若没出现 UXSTUB2 标记行：原样回传完整日志，不要自行改文件、不要重试超过 1 次（第二次仍失败就停，判读由 Muse 做）。

## 4. 红线（与历次探针一致）

- 只走 SD cfgload 链；**不写 eMMC/CE_FLASH、不改 env、不发 fastboot 命令**。
- 拔卡即回滚：拔掉 TF 卡后盒子应照常从 eMMC 启动 LineageOS，顺手验证一次并记录。

## 5. 回传清单

1. 串口日志全文（原始文件，注明 md5 与字节数）。
2. 四个上卡文件的 md5 核对结果。
3. 一句话说明：是否一次成功、EL/SPSEL 实际读数（照日志原文抄）、拔卡后 LOS 是否正常启动。
