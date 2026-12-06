# 变更记录（CHANGES）

编号 C#### 与 tvbox 项目共用序列，权威索引在 `~/workspace/tvbox/changes/CHANGES.md`（如需登记跨项目变更）。本项目内的文档与代码变更先记在这里，注明日期、内容、依据。

| 编号 | 日期 | 变更 | 依据 |
|---|---|---|---|
| —（项目内记） | 2026-11-28 | 建立项目目录与初始文档集：README、AGENTS、METHOD、PLAN、PORTING-RECORD、INVENTORY、DECISIONS、notes/01–03、evidence/findings 指针 | 老板 2026-11-28 指令；E0013/E0014、F0011/F0012 |
| —（项目内记） | 2026-11-30 | WP4：修正 `Resources/Configs/x96maxplus.toml` 的 [boot_image] 段（base/kernel_offset 折算错误致 kernel_addr 实为 0x10080000；pagesize 死键）→ base=0x01000000 + 与 losboot 逐字段相同的地址口径；组装探针 C 的 SD 套件并写全套校验脚本（27 项全过） | notes/12；E0023/F0020（页长双实证）；losboot.img 头解析（WP4 实测） |
| —（项目内记） | 2026-11-30 | 修复 Sm1Pkg PlatformPeiLib：桩函数改为发布 FV HOB（BuildFvHob(PcdFvBaseAddress, PcdFvSize)），INF 补 PcdLib/HobLib 与 FixedPcd 声明——探针 C 第一轮 FV 解压 Not Found 的根因修复 | E0032、F0023、notes/13 |
| —（项目内记） | 2026-11-30 | 阶段 2 后半 DarwinBoot 集成（构建侧）：`DeviceBuild.py` 的 PackagesPath 增加 `$UNIXNU_ROOT/drivers/DarwinBoot`；`x96maxplus.dsc` [Components] 增加 DarwinBoot.inf（不进 FDF——成品 .efi 随载荷以 [[driver]] 条目加载，上游流程）；本地 DEBUG 构建成功产出 DarwinBoot.efi（36,864 B） | notes/16；E0039、F0030 |
| —（项目内记） | 2026-11-30 | DarwinBoot 本地分叉：克隆的 DarwinBootPkg 复制为我方 `Platforms/Amlogic/DarwinBootPkg`（DeviceBuild.py 的 PackagesPath 相应改为本地解析，上游克隆保持只读）；三补丁——Boot() EL 门槛放行 EL2、DarwinEnter 增加 EL2→EL1 的 eret 交接路径、DARWINBOOT 输出经 DbgPrint 镜像串口；新 DarwinBoot.efi 37,376 B（sha256 eae7ed67…），反汇编核验 eret 路径无误 | E0042、F0033、notes/16 |
| —（项目内记） | 2026-11-30 | DarwinBoot 分叉续补丁（同上本地分叉内）：①判别仪表——DarwinBoot.c 交接摘要加 HCR_EL2 行；Entry.S 在 EL2 路径装 VBAR_EL1 桩（DBEL1 打印 ESR_EL1/ELR_EL1）并在 eret 前经 UART 直写回读 HCR/SPSR/ELR（DBE2 行）；仪表版 .efi sha256 449e0ecd…，探针 F 两启设备用毕（E0046）。②HCR 修复——Entry.S 的 EL2 路径不再 OR 固件 HCR_EL2，改写中性值 0x80000000（仅 RW，清 TGE/IMO/FMO/AMO），摘要行注释同步；依据 E0046/F0037，待探针 G 设备验证 | E0045、E0046、F0036、F0037、notes/18 |
