# 探针 C 判读清单（给好运来，日志回传后用）

日期：2026-11-30。任务书《任务书-确认构建与探针C-给本地Agent.md》已由老板批准（2026-11-30 11:08），全文已发给老板转交本地 agent。本清单只用于回传日志的判读，不发给本地 agent。

## 验收门（阶段 1 的门）

- 串口出现固件侧输出（SEC/DXE 横幅或 UEFI shell），FD 落点 0x40000000 与内存图一致；全程拔卡回滚、零 eMMC 写入（notes/06、PLAN.md）。
- 预期输出（任务书第二部分 §3）：BL/U-Boot/cfgload 之后 bootm 解压并跳入固件，随后出现 DEBUG 构建的 SEC 版本行、内存图与 DXE 驱动的调试输出、BDS 消息。WP2 已把 SEC 版本打印与全部 DEBUG() 输出从第一行起接到真串口（UART 0xff803000，notes/10 §5）。

## 回传物核对（缺一件即记为待补，不先下结论）

1. `build-wp234-r1.log` 全文；产物：`SILICIUM_UEFI.fd` 应为 **8,388,608 B**，`Mu-x96maxplus.img` 应为 **282,624 B**（md5 仅记录参考，构建机差异）。
2. `serial-20261130-probec.log` 全文（150 秒窗口）。
3. 卡文件 md5 核对记录：cfgload `55eac14fb9284fa201f570247b5dc5ef`、uxcfg2 `8934170de2d480d456de77dc0ad118e1`、uxdtb.img `b3d56cc0c9603ee3d9dcde5f1e5dc7cc`、uxboot.img `3bd217ddbfea2f28310a2cbfb9dd31f0`。
4. 回滚验证结果：拔卡再上电，LineageOS 正常启动（`sys.boot_completed=1` 或见 Android 桌面）。
5. 执行说明（每步实际所见、偏差与异常原文）。

## 逐项判读

| 检查项 | 通过标准 | 不通过时先看什么 |
|---|---|---|
| 覆盖包核对 | v5 zip 26,935 B，sha256 `dd23b357ea7cb74701d4fe5b19247fb7067467c62a71ab29b76f60c4ff3c4725` | 不符即停是任务书纪律，构建结果不算数 |
| 确认构建 | FD 8,388,608 B、img 282,624 B，日志无 error | 构建失败则本轮到此为止，不进入上机；日志原文登记，不自行改文件让 agent 重跑 |
| SD 套件 | 套件 zip sha256 `082417e1…`，4 文件 md5 全对；卡上用的是套件包里的 uxboot.img，不是第一部分本地构建产物 | 任一不符即停；注意 WP0.5 文件集已备份到 `D:\caogao\uxprobec\backup-wp05\` |
| bootm 交接 | 日志出现与历次相同的 BL/U-Boot/cfgload 输出后 bootm 解压并跳入 | bootm 报错原文是第一判据；入口按 WP0.5 实测走 EL2（CurrentEL raw 0x8，SPSel=1），SEC 走 EL2 分支 |
| 固件输出 | 串口出现 SEC 版本行及之后输出 | 无输出：先确认 bootm 是否报错、是否跳入，再看地址/FD 落点；乱码：先怀疑波特率/时钟树假设（notes/06 风险表：时钟树假设不成立则把 meson 时钟最小初始化加入平台包，需先报老板）；中途停住：记录停在哪一行原文 |
| BDS 行为 | BDS 打印找不到启动设备并停住**不算失败** | 阶段 1 不依赖文件系统（DiskIo/Partition/Fat 属 WP6，notes/11）；串口输出已成立即算过门 |
| 上电时长 | 总时长约 2 分钟内，日志窗口结束即断电 | 异常发热立即断电并记录；固件无看门狗喂狗与温控 |
| 回滚 | 拔卡后 LOS 正常启动 | 回滚失败是最高优先级问题，先于一切结论处理 |

## 分支与下一步

- **过门**：阶段 1 关闭。登记证据/结论编号（E/F），归档日志原件到 `logs/`；下一步是 WP6（DiskIo/Partition/Fat + UniXNU 模块，notes/11）与阶段 2 规划，单独报老板，不自动开工。
- **固件无输出但 bootm 正常跳入**：本身也是结果。按停点分流：SEC 入口/EL2 分支、FD 落点与内存图、串口库寄存器事实（TX 经 WFIFO/STATUS/TX_FULL-bit21，RX 未实现）逐项复核；不在本地 agent 侧试错改文件。
- **构建未复现**：先比对日志与本地已验证构建的差异（WP4 曾抓出 kernel_addr 算术错与死 `pagesize` 键两类同类错误），再决定是否发新一轮。
- **任何分支**：结论挂证据编号；无充分证据的标假设并写清还缺什么（按六条方法）。

## 证据锚点（按项目规矩：结论挂证据号）

- 入口 EL2 + SPSel=1：E0030 / F0021（WP0.5 实测：CurrentEL raw 0x8）。
- WP1 空 FD 双环境构建成功、FD 8,388,608 B、基址 0x40000000、必须 DEBUG：E0031 / F0022。
- cfgload→bootm 通道已证：E0023 / F0020（探针 B 两遍一次成功）；Amlogic 8 字节脚本头格式亦见 E0023。
- UART 0xff803000、GIC/定时器地址、reserved-memory：E0025（losdtb 全树解析）。
- SEC 入口 EL1/EL2 双分支、BootShim 不碰 x0、入口契约：E0029（WP0 研读）。
- WP2–WP4 本机验证细节（内存图活 FDT 交集、串口库、APRIORI/DXE 清单、toml 打包修正）记在 notes/10–12，尚未单独编 E 号；探针 C 结果回来时与本轮一并登记 E/F 编号。
- 本清单依据：notes/06（验收门与 WP5 定义）、notes/10 §5（串口覆盖）、notes/11（WP3 装配与 BDS 无启动设备说明）、notes/12（WP4 打包审计）、PLAN.md（阶段验收门）、任务书全文。

## 备注

- 日志回传后先归档原件再判读；判读结果报老板时先给结论再给细节。
