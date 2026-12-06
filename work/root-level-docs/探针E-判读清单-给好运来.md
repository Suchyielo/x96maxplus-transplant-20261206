# 探针 E 判读清单（给好运来，日志回传后用）

日期：2026-11-30。任务书《任务书-探针E-DarwinBoot-20261130.md》已由老板批准（2026-11-30 14:03），套件与任务书已传 lingling 并双双核对哈希（zip sha256 `ff296523…`、任务书 md5 `7939aee5…`），转发文本已发给老板转交本地 agent。本清单只用于回传日志的判读，不发给本地 agent。

## 验收门（阶段 2 里程碑 4）

- 日志里按顺序出现：新配置行 → `DARWINBOOT: loader v2 installed EL1` → xnu 交接行 → ARM64/command line 行 → `DARWINBOOT: inputs validated; exiting boot services`。最后一行出现即里程碑 4 达成。
- 此后盒子行为（挂死 / 输出 XNU 早期日志 / 重启）只记录不判读——交接后失控属预期，XNU 交接后的行为属阶段 3。
- 本轮是关键轮次（首次内核交接，启动链形态变化），带拔卡回滚采集；回滚失败是最高优先级问题，先于一切结论处理。

## 回传物核对（缺一件即记为待补，不先下结论）

1. `serial-20261130-probee.log` 全文（上电后 120 秒或日志静止 30 秒为止）。
2. `serial-20261130-probee-rollback.log` 全文（拔卡，LineageOS 正常启动确认）。
3. 两份日志的 md5；卡文件回读记录：uxboot.img 新 md5 `4a3068508a9d3230c645d7c9b8c740ed`，其余三件未变（cfgload `55eac14fb9284fa201f570247b5dc5ef`、uxcfg2 `8934170de2d480d456de77dc0ad118e1`、uxdtb.img `b3d56cc0c9603ee3d9dcde5f1e5dc7cc`）；旧 uxboot.img 已备份到 `D:\caogao\uxprobec\backup-probed-r4\`。
4. 执行说明（每步实际所见、偏差与异常原文）。

## 逐项判读（按出现顺序）

| 检查项 | 通过标准 | 不通过时先看什么 |
|---|---|---|
| 固件段 | 与探针 D 第四轮相同的 BL/U-Boot/cfgload → bootm → SEC/DXE/BDS 输出（固件与 D 轮同配置，DarwinBoot 不在 FD 内） | 固件段异常先按探针 D 的判读分流，不归到 DarwinBoot 头上 |
| 配置加载 | `config: loaded \EFI\UniXNU\unixnu.toml`、`config: 3 entries, 1 drivers, …`（以任务书为准） | 出现内置 4 条目配置 = 载荷卷路径没读到（探针 D 第三轮同类故障是 FAT16 无 LFN 项；本轮载荷已带 LFN，见 E0040④）；先核对 toml 在卡上、FAT 读回是否一致 |
| DarwinBoot 装机 | `DARWINBOOT: loader v2 installed EL1`（EL 必须是 1） | 无此行：先看 [[driver]] 条目是否加载了 DarwinBoot.efi、app 是否报加载失败；`unsupported inputs or exception level` = CurrentEL≠4（须 EL1，E0039②）或条目形态问题 |
| 条目交接 | `UNIXNU: boot: entry 'xnu-ipad'`、`UNIXNU: xnu: handing off 0 staged kext(s) to loader` | `UNIXNU: xnu: no loader protocol installed` = DarwinBoot 驱动没装上（回上一步）；菜单停住没自动进 xnu-ipad = 配置解析问题 |
| DarwinBoot 接管 | `DARWINBOOT: ARM64 va=0xfffffff00527c000 pa=0x… entry=0x…`；`DARWINBOOT: command line: -v debug=0x14e` | `DARWINBOOT: boot refused: …` = DarwinBoot 校验拒绝，后面的状态字关键；按 E0039② 的硬拒绝条件分流：KextCount≠0（本轮应为 0）、条目带 dtb（本轮禁设）、CurrentEL≠4 |
| 交接完成 | `DARWINBOOT: inputs validated; exiting boot services` | 出现即里程碑 4 达成；此后任何输出只记录 |

## 已知非阻塞项（见到也不算失败）

- `ConIn Not Found`：输入侧已知债务（串口 RX 未实现），探针 D 已确认非阻塞，留待阶段 3。
- BL30 `DMC_CHAN_STS` DDR suspend 循环：探针 D 第四轮单次出现（1,045 行、无完成），与载荷改动弱相关；本轮若再现才调查，若不出现则不提。

## 分支与下一步

- **里程碑 4 达成**：登记证据/结论编号（E/F），归档两份日志原件到 `logs/`；下一步是阶段 3（XNU 交接后行为、串口 RX、GPU/VPU/Wi-Fi 驱动线），单独报老板，不自动开工。
- **停在 DarwinBoot 装机前**：本身也是结果。按停点分流：载荷卷/FAT 读取、[[driver]] 加载、EL 值；不在本地 agent 侧试错改文件。
- **DarwinBoot 校验拒绝**：把 `boot refused` 后的状态字原文逐字登记，对照 E0039 的三条硬拒绝条件与 notes/16 的契约表，先定是条目形态、内核解析、ADT 槽位还是 trustcache 容器问题，再决定下一轮改哪一件。
- **任何分支**：结论挂证据编号；无充分证据的标假设并写清还缺什么（按六条方法）。

## 证据锚点（按项目规矩：结论挂证据号）

- 探针 E 套件就绪、52/52 校验、内核切片哈希与 profile 钉子一致：E0040 / F0031（内核切片 sha256 `f18b4df8…`；trustcache 容器哈希 `7416ca4f…`；uxboot.img md5 `4a306850…`）。
- DarwinBoot 载荷契约（拉起方式、硬拒绝条件、文件契约、EL1 要求）：E0039 / F0030；详见 notes/16。
- IPSW 素材身份与四件形态（LZFSE 未加密 kernelcache/DeviceTree、裸 trustcache）：E0038 / F0029（F0029 内核口径已由 E0040 更正）；详见 notes/15。
- 固件段基线（探针 D 第四轮：配置加载、2 条目、菜单超时 3000 ms、ASSERT 0）：E0037 / F0028。
- 本清单依据：任务书《任务书-探针E-DarwinBoot-20261130.md》、notes/15、notes/16、E0040/F0031。

## 备注

- 日志回传后先归档原件再判读；判读结果报老板时先给结论再给细节。
- 老板已批准本轮并转发任务书；本地 agent 执行中，日志未回传——本清单是判读前准备，不向老板另发消息。
