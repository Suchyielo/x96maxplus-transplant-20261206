# X96max+ → Apple TV 方向移植项目（X96max+-transplant-appletv）

- 建立日期：2026-11-28
- 目标：在 X96max+（Amlogic S905X3 / 4 GB / 32 GB eMMC）上，沿 UniXNU 路线向 Apple TV 方向推进——即让这台盒子经 UEFI 启动苹果系系统（最终目标 tvOS 形态；tvOS 在 UniXNU 无现成 profile，属自研工作，见 PLAN.md 的阶段与门）。
- 性质：**研究线项目**。老板 2026-11-28 已定决策“先做 UniXNU 可行性取证”（见 tvbox 项目 DECISIONS.md），本项目是该决策的执行载体。
- 上级/姊妹项目：`~/workspace/tvbox/`（备份、LOS24BF 归档、UniXNU 克隆与全部前期取证都在那里）。**证据/结论编号全局共用 tvbox 的序列**（E####/F####），权威索引在 tvbox 的 `evidence/EVIDENCE.md` 与 `findings/FINDINGS.md`；本项目内 evidence/、findings/ 只放本项目的单篇文件与指针，不另起编号。

## 目录

| 路径 | 用途 |
|---|---|
| `README.md` | 本文件：项目总览 |
| `AGENTS.md` | 给在本项目工作的 AI agent 的指令（仿 UniXNU 体例：职责、必读、纪律） |
| `METHOD.md` | 开发方法：老板 tvbox 六条规则 + UniXNU 的 AGENTS/移植记录制度 + 老板 LOS 移植的实证教训，三者合并 |
| `PLAN.md` | 分阶段计划（对齐 UniXNU bring-up 的 Stage 0–7），每阶段有进入条件、产出、验收门 |
| `PORTING-RECORD.md` | 移植记录（仿 UniXNU porting.toml 的 14 个领域）：每领域的现状等级、证据、缺口、下一步 |
| `INVENTORY.md` | 材料清单：本项目依赖的全部资料在哪、读到什么程度 |
| `DECISIONS.md` | 本项目决策记录 |
| `notes/` | 阅读/分析笔记，一主题一篇，头部注明来源与已读/未读范围 |
| `evidence/` `findings/` `changes/` | 指针与单篇文件（编号登记在 tvbox 索引） |
| `src/` | 将来放自研仓库：`UniXNU-s905x3-common`（SoC 层）、`UniXNU-x96maxplus`（设备层）、`uefi-x96maxplus`（固件层）的本地工作副本 |
| `work/` | 工作副本与中间产物（原件永远只读，改前先拷到这里） |
| `logs/` | 串口/启动日志原件（命名 `serial-YYYYMMDD-主题.log`） |

## 当前状态（2026-11-28）

- 可行性取证已完成两轮 + fxjl 复盘一轮：结论 F0001/F0006–F0012（tvbox 索引）。
- 一句话现状：**性能约 Apple TV HD（A8）档（F0006）；tvOS 文件可公开下载但 UniXNU 无 tvOS profile（F0007）；Mu-Silicium 无 Amlogic 移植、UEFI 层要从零做（F0008/F0010）；第 1 层 bootm 交接已有两条本机成功先例、cfgload 是唯一已验证送内核通道（F0012）；GPU/网络在 XNU 侧均需自研驱动（F0009/F0010）。**
- 下一步（最近）：2026-11-29 串口只读采集（清单在 tvbox `notes/串口采集清单-20261129.md`，已加查 `help fastboot`），为 Stage 0/1 提供一手输入。

## 硬规则（摘要，全文见 METHOD.md）

1. 原件只读：`tvbox/bf/`、`tvbox/bf-slimbox-coreelec/`、老板电脑上的原文件，永不直接改；工作副本进 `work/`。
2. 在老板电脑上运行任何东西，先说明、经老板同意后才运行；工作文件放 `D:\caogao`，不落 C 盘。
3. 对盒子的写操作（刷分区、改 CE_FLASH、saveenv 等）必须先有回滚方案并经老板确认；串口首轮只读。
4. 每个结论挂证据编号；证据不足标“假设”并写清还缺什么。
