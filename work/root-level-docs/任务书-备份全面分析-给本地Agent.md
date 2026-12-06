# 任务书：五件备份的全面分析（在 lingling 上运行 Muse 的脚本包）

发给：运行在老板电脑（lingling，Windows 11）上的 AI agent
日期：2026-11-29
一句话：Muse 的虚拟机性能弱（1.5 个共享 vCPU），大镜像分析跑不动；老板已批准把全面分析放到 lingling 上跑。Muse 已写好一个自包含分析脚本（附件 zip 内 `full_analysis.py`，纯 Python 标准库 + 调用 7-Zip），你负责环境检查、运行、把报告交回。**脚本只读原始备份、只写 `D:\caogao\tvbox-full-analysis\`，不装任何软件。**

## 1. 要回答的问题（报告的看点）

1. 两份 CE_FLASH（LOS 时代与 slimbox 时代）里 CoreELEC 的**确切版本**（SYSTEM squashfs 内的 etc/os-release）。
2. `ro.soc.model=AMLS905Y3` 的出处（F0004 遗留问题）：system/vendor 的 build.prop 里有没有、运行时快照里哪份有。
3. `env.img` 里的 U-Boot 环境与此前串口抓到的 printenv（E0017）是否一致（脚本只出全文，判读由 Muse 做）。
4. 五个包的完整盘点：01 的 26 个分区逐个定性 + bootloader/vbmeta/boot/dtbo 深挖；slimbox 时代的 build.prop 与版本；05 运行时快照全索引；data-keyfiles 的 118 个应用包结构清单；data-extra 的 21 份 tombstone 崩溃签名。

## 2. 物料与路径

- 脚本：附件 `full-analysis-kit.zip` 内的 `full_analysis.py`（先核对：解压后大小应为约 28 KB；脚本对原文备份只有读操作）。
- 输入（脚本内置路径，一般不用改）：
  - 四件套：`D:\opoocode\X96max+\fxjl\LOSxq\bf\` 下的 `01-分区镜像.rar`、`05-运行时.rar`、`data-keyfiles.tar.gz`、`data-extra.tar.gz`；
  - 第五件 `x96-backup-full.rar`：脚本会自动在 `D:\opoocode` 下递归查找；**若找不到，脚本会把 slimbox 一节标为跳过并继续**——你在说明里注明即可，不要为找它去翻其他盘符。
- 输出：`D:\caogao\tvbox-full-analysis\`（`run.log`、`report\SUMMARY.md` + 四份分报告、`report\artifacts\` 小件原件、`work\` 中间物）。

## 3. 运行前检查（任一不过，先停下报告，不要自行安装软件）

1. PowerShell 7（`pwsh`）可用。
2. Python ≥ 3.8：依次试 `py -3 --version`、`python --version`，记下实际用的那个和版本号。
3. 7-Zip 命令行可用：`7z` 在 PATH 中，或 `C:\Program Files\7-Zip\7z.exe` 存在。若都没有——**停**，写明情况交回（脚本也会生成 `report\BLOCKED.md`），装不装由老板决定，不要擅自安装。
4. D 盘剩余空间 ≥ 12 GB（全解压峰值约 8 GB）。不足则停下报告。

## 4. 运行

```powershell
mkdir D:\caogao\tvbox-full-analysis -Force
# 把 full_analysis.py 放到 D:\caogao\tvbox-full-analysis\
cd D:\caogao\tvbox-full-analysis
py -3 .\full_analysis.py    # 或 python .\full_analysis.py（用第 3 节确认的那个）
```

- 脚本按节输出进度（控制台 + `run.log`），四节互相隔离：一节失败会在 SUMMARY 里标 FAILED 并继续跑完其余节——**不要因为一节 FAILED 就重跑或改脚本**，把 SUMMARY 原样交回即可。
- 预计在本机（Ryzen 5 5600）上是分钟级到十几分钟；若单节超过 40 分钟无新日志，把 `run.log` 尾部发回并停下报告。
- 跑完以 `run.log` 出现 `ALL DONE` 为准（或进程退出码非 0 时把控制台尾部一并交回）。

## 5. 禁止事项

- 不修改、不移动、不删除任何原始备份文件；不把输出写到 `D:\caogao\tvbox-full-analysis\` 以外（C 盘尤其不行）。
- 不安装任何软件/驱动/运行时（Python、7-Zip 缺失都走"停下报告"路径）。
- 不改脚本内容（某节 FAILED 是有效结果，判读归 Muse）。

## 6. 交付物

1. `report\SUMMARY.md` 的**全文**（贴在回复里或作为文件发回均可）。
2. 简短说明：用的 Python 版本、7-Zip 路径、D 盘运行前后剩余空间、总耗时、`report\` 目录清单（含各文件大小）、有没有 FAILED/BLOCKED、slimbox 包是否找到（路径）。
3. 报告目录留在原地即可——Muse 会自己用 SCP 取 `report\`（几 MB）；`work\` 中间物（几个 GB）不用发，留在 D 盘待 Muse 判读后再定去留。
