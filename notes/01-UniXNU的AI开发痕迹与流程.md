# UniXNU 的 AI 开发痕迹与开发流程

- 日期：2026-11-28
- 来源：`~/workspace/tvbox/src/UniXNU/`（HEAD fdf81eaa）本地克隆普查，登记为证据 **E0013**，结论 **F0011**。
- 已读（逐字读完）：根 `AGENTS.md`；`drivers/DarwinBoot/AGENTS.md`、`drivers/GopFramebuffer/AGENTS.md`、`drivers/ArmCpu/AGENTS.md`、`kits/XnuPrelink/AGENTS.md`、`examples/device/AGENTS.md`；`CONTRIBUTING.md`；`docs/contributing/repository.md`；`docs/porting/records.md`；`.github/workflows/porting-record.yml`；`docs/porting/soc-support.md` §3 与 `docs/porting/steps.md` 前 90 行；`reports/fork-coverage-20261117.md` 前 60 行。
- 未读：其余 16 个组件 AGENTS.md 的逐字比对（已用行数核对同为 39 行同构，仅 DarwinBoot/GopFramebuffer/ArmCpu/XnuPrelink 逐字读过）；`docs/porting/device-repository.md`、`migration.md` 全文（仅 grep 命中行）；子模块源码。

## 1. 有没有“使用 AI 的痕迹”？——有，而且是制度性的

**没有署名性痕迹**：定向 grep（claude/anthropic/chatgpt/codex/copilot/aider，覆盖 .md/.py/.yml/.toml/.sh，排除社区设备页）没有任何具体 AI 产品名或 Co-authored-by 署名，命中全是变量名 `cursor` 之类的误报。

**有结构性痕迹，且非常系统**：

1. **AGENTS.md 体系**。根目录 AGENTS.md 只有一行 “See docs.”，但每个组件子仓库都有自己的 AGENTS.md——本地克隆里数到 21 个（drivers 13 + kits 5 + examples/device 等）。组件版是同构的 39 行模板：
   - 标题就是 `# Agent instructions`；
   - `Responsibility`：一句话、逐个组件不同（如 DarwinBoot = “Maintain UEFI XNU loader”，GopFramebuffer = “Maintain UEFI GOP framebuffer and MobileFramebuffer integration”）；
   - `Required reading`：编号清单，指向本仓 README、组件目录页、所选 SoC 与 OS profile、移植/内核/镜像组装文档——**先读什么、后读什么写死**；
   - `Component selection`：先搜目录与现有实现再加新能力；共享代码放组件/SoC 仓，板级配置放设备仓；
   - `Build and verification`：跑消费方组件的构建命令；**报告命令、结果、源码版本、所需输入；硬件观测与构建结果分开报告**；
   - `Documentation`：同步维护 README 与中英双语站点页。
2. **设备仓库模板更长**：`examples/device/AGENTS.md`（标题 “Device agent guide”）按任务列必读表，给出 `scripts/package.sh --check` 的校验优先流程、porting record 更新纪律、本地构建与启动诊断（green-bar 诊断）、硬件适配顺序。
3. **文档明文把 agent 列为一等读者**：
   - `docs/contributing/repository.md`：“Each maintained repository has a concise README and root AGENTS.md”；“Official devices maintain porting.toml **for maintainers and agents**”；
   - `docs/porting/migration.md`：交接报告是 “when handing the migration to another maintainer **or agent**”；
   - `docs/porting/steps.md` 第 1 步：“Read the target repositories' root AGENTS.md”；
   - `docs/porting/soc-support.md` §3：新建 SoC 仓库的结构里 AGENTS.md 是必备文件（“Root AGENTS.md lists responsibilities and required reading”）。
4. **机器可检的移植记录制度**（`docs/porting/records.md` + `.github/workflows/porting-record.yml` + `scripts/porting-record.py`）：
   - 每台设备一份 `porting.toml`：14 个必填领域，每领域 inputs/configuration/procedure/findings/completion/limits/next_action/evidence；
   - 完成度五级：planned → implemented → host-verified → device-verified（后两级证据必须含命令、完整 40 字符 commit、可访问日志）→ not-applicable；
   - CI 在 PR 上跑 checker：**改了代码路径就必须有对应领域更新 findings/evidence**，否则检查不过；评审者核硬件事实、证据质量、组件复用与所称等级；
   - 站点每天两次自动扫描设备仓库、按记录生成中英设备页——记录即文档。
5. **轮次（R 编号）迭代**：设备页里 e5 的进展以 R337–R390 这样的轮次编号推进（第二轮笔记 E0012），一轮一个有界改动 + 一次上机证据。这与高频 agent 迭代的节奏吻合。

**判断**：UniXNU 的开发流程是“为人 + AI agent 共同优化”的：文档写成 agent 能直接执行的指令与清单，记录写成机器能校验的结构，迭代以小轮次 + 证据推进。证据只证明流程为 agent 优化，不证明每一轮的执行者都是 AI——这一点在 F0011 里已分开标注。

## 2. 我们能学什么（已落进 METHOD.md）

| UniXNU 的做法 | 我们的对应落地 |
|---|---|
| 每仓 AGENTS.md（职责+必读+验证报告格式） | 本项目 AGENTS.md 已建；将来三个自研仓库（s905x3-common / x96maxplus / uefi-x96maxplus）建仓第一批文件就含 AGENTS.md |
| porting.toml 14 领域 + 五级完成度 + CI 强制同步 | PORTING-RECORD.md（同构 14 领域）；无 CI，靠 METHOD.md 收尾自查清单强制 |
| R 轮次迭代、一轮一证据 | 阶段内实验编号推进，一轮只动尽量少的变量 |
| 构建结果与硬件观测分开报告 | 写进本项目 AGENTS.md 的 Evidence discipline |
| 组件目录先行（先搜 catalog 再写新代码） | 动手前先查 UniXNU components.toml 与现有组件（尤其 GopFramebuffer、ArmCpu、RamBlock、ArmDTPlatform 与本机相关者） |
| 交接报告格式（migration handover） | 与老板 fxjl/HANDOFF.md 的体例合并为我们的交接制度（METHOD 第 12 条） |
