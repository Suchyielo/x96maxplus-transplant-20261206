# 决策记录（DECISIONS）

## 2026-11-28 · 建立本项目，研究线优先

- 背景：老板 2026-11-28 在 tvbox 项目已定“先做 UniXNU 可行性取证”（tvbox DECISIONS.md 首条）；当晚老板进一步要求探索 UniXNU 的 AI 开发痕迹、复盘其 LineageOS 移植全过程，并建立 X96max+-transplant-appletv 新项目推进 Apple TV 方向。
- 决定：①新项目独立成目录 `~/workspace/X96max+-transplant-appletv/`，证据/结论编号与 tvbox 共用序列，避免两套索引打架；②开发方法采用 METHOD.md（老板六条规则 + UniXNU 的 AGENTS/移植记录制度 + fxjl 实证教训）；③推进路线采用 PLAN.md 的阶段 0–5，阶段门不过不跳级；④OS profile 顺序先现成 iPadOS 打通全链、tvOS profile 后置自研（F0007）。
- 依据：E0013/F0011（方法）、E0014/F0012（启动链）、F0006–F0010（可行性边界）。

## 2026-11-30 · WP9 构建主机选 C 分工

- 背景：WP9（预链接内核，里程碑 5 闸门）的构建输入清单完成（notes/21）：macOS 路径无 Mac 可用、官方 GitHub runner 只出日志不出镜像；Linux 路径官方支持。候选主机只有 Muse 的 VM（1.5 共享 vCPU/6 GB）与 lingling WSL2（Ryzen 5 5600/16 GB）。
- 决定（老板 2026-11-30 选定）：**C 分工**——摸索与配置工作（设备仓库编写、defconfig/fetch/tree、预链接干跑）在 Muse 的 VM 上做（用 UniXNU 工作副本，只读克隆不动）；xnu 全量编译（`build kernel`）放 lingling WSL 跑（tmux 托管，本地 agent 只启停取日志）；两边共用同一设备仓库与 unixnu.lock。
- 依据：notes/21（输入清单与主机评价）、building.md 的 Linux 构建路径。

## 2026-11-30 · 最终目标系统定版 tvOS 17.6.1

- 背景：阶段 3 以 iPadOS profile 打通全链后，阶段 4 要自研 tvOS profile，最终系统选哪个 tvOS 版本/供体需定版。约束有三：供体 SoC 与路径的契合度、XNU 版本与 UniXNU 钉版的代差、素材可获取性。
- 决定（老板 2026-11-30 批准并行解剖）：**最终目标 = tvOS 17.6.1（21M80，tvOS 17 终版）**。推进顺序不变：先 iPadOS 到用户态（阶段 3），tvOS profile 阶段 4 自研。供体策略：以 AppleTV5,3（HD，A8/t7000）的 restore IPSW 为解剖与形态供体（已完成，notes/26）；AppleTV6,2（4K 一代，与我方同为 A10X）无 restore IPSW，其 kernelcache 走 OTA 路线按需取。
- 依据：E0051/F0042——tvOS 内核 xnu-10063.143.1 与在用钉版 10063.141.1 同代；5,3 包身份/哈希验真；6,2 无 restore 包见 TheAppleWiki 17.x 固件表。功能边界（老板已知悉）：Dolby Vision/Atmos 等依赖 VPU/HDMI/GPU 的 XNU 驱动，均属链条末端（阶段 5+），不在"tvOS 能启动"的交付范围内。
