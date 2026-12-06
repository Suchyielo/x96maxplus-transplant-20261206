# X96max+ → Apple 系统移植（UniXNU 路线）

在 X96max+ 电视盒子（Amlogic S905X3，4 GB RAM）上，沿
[UniXNU](https://github.com/) 路线（UEFI 启动非苹果 ARM64
设备上的苹果系系统）推进移植：自研 UEFI 固件、MesonMmc
原生存储驱动、XNU 侧 GICv2/串口控制台支持，目标先在
iPadOS 用户态落地，最终转向 tvOS 17.6.1 形态。

本仓库是该项目的**文档与源码导出**（私有）：移植记录、
分析笔记、证据登记、自研驱动源码与脚本、各轮串口日志。
完整档案（含 IPSW、镜像、构建产物）保存在项目本地，
不在本仓库，原因见 EXPORT-NOTES.md。

## 当前状态（2026-12-06 更新）

- **tvOS 17.6.1（21M80）用户态已跑通**：APFS 根卷从 SD 的 OS 窗口挂载、Data 卷（内存种子）
  `/private/var` 可写、keybag + `DONE MKB_INIT`、`mount-phase-1/2` 全过、
  `Early boot complete. Continuing system boot.`、54 个启动任务、`crashed: 0`（b89–b112 稳定基线）。
- **数据持久化（SD 写入）暂停**：SD 写在「成功回执后卡静默」处卡住（b113–b115），
  四个寄存器级事实已整理成上游贡献项。
- **显示线已定论为负结果**：厂商 U-Boot 早期会点亮 VPU/HDMI（666 MHz、`0xdf800000` 3840×2160、
  VIC 97、HPD=1），但交接前关掉；此后 XNU 读 VPU 硬挂、U-Boot 命令行读外设 `Synchronous Abort`、
  涂帧缓冲屏幕无反应。完整证据与三条出路见
  [`docs/display/VERDICT-b116-b132.md`](docs/display/VERDICT-b116-b132.md)。
- **本轮新增**：显示终局结论、上游贡献包、twilight 镜像拆解、参考源码分析、
  本机厂商固件分析（DTS/env/FIP）、`preflight.py`（33 项）、U-Boot 串口命令行工具一套。

## 目录地图

| 路径 | 内容 |
|---|---|
| `PORTING-RECORD.md` | 移植主记录（续 1 起，按轮追加；状态以此为准） |
| `HANDOVER.md` | 交接文档：定数、已关闭问题、机器清单、轮次操作手册 |
| `notes/` | 分析笔记，一主题一篇（01–82） |
| `evidence/` `findings/` | 证据 E#### / 结论 F#### 登记表（与 tvbox 项目共用编号） |
| `changes/CHANGES.md` | 变更登记 |
| `src/` | 自研源码正本存档：MesonMmc 驱动、ArmCpu/RamBlock 分叉、设备仓库 |
| `lingling-current/` | 2026-12-04 从执行机（lingling）回拉的驱动当前状态快照，出处见其内 README |
| `work/` | 各工作包目录：脚本、任务书、套件配方；`work/probeL1/` 含各轮串口日志，`work/root-level-docs/` 是根目录级文档（检查清单、RUNBOOK、早期任务书） |
| `logs/` | 早期串口/启动日志原件；`logs/session-2026-12-06/` 是本轮关键日志 |
| `docs/display/` | 显示线：终局结论、移植计划、参考源码索引与分析、twilight 对照 |
| `docs/reports/` | `REPORT-tvos-x96maxplus-b89-b116.md`（本阶段完整工程报告，11 节 20 表） |
| `docs/upstream/` | `UPSTREAM-CONTRIBUTIONS.md`（5 项，含 diff 草图与可直接粘贴的英文 issue 正文） |
| `analysis/vendor/` | 本机厂商固件分析：g12a DTS、`env.img` 提取、FIP/内核形态结论 |
| `tools/` | `preflight.py`、载荷构建/拼接、串口抓取、U-Boot 命令行工具、摘要校验 |
| `patches/` | 各轮补丁脚本（`bNN-主题.py`，均支持 `--revert`） |
| `PUSH.md` | 本目录推到 GitHub 的步骤 |
| `PROJECT-README.md` | 项目本地 README（2026-11-28 建项版，留底） |
| `EXPORT-NOTES.md` | 导出范围、排除项与脱敏说明 |
| `AGENTS.md` `METHOD.md` `PLAN.md` `DECISIONS.md` `INVENTORY.md` | 项目规矩、方法、计划、决策与材料清单 |

## 阅读顺序

先 `HANDOVER.md`（全景与定数），再 `PORTING-RECORD.md`
末尾若干续篇（最新进展），细节查 `notes/` 与证据登记。
