# 材料清单（INVENTORY）

建立：2026-11-28。只追加，纠错注明日期与依据。

## 一、本机已有材料（Muse 电脑）

| 材料 | 位置 | 状态 |
|---|---|---|
| LineageOS 运行系统备份（4 文件，2.19 GB） | `~/workspace/tvbox/bf/`（只读） | 已清点，见 tvbox INVENTORY.md |
| 购机时 Slimbox+CoreELEC 双系统备份 | `~/workspace/tvbox/bf-slimbox-coreelec/x96-backup-full.rar` | 已清点（E0007/F0005）；CE_FLASH.img 内含 CoreELEC 的 kernel.img/dtb.img，是阶段 0/1 的重要样本（头 v0 AArch64 先例，E0014④） |
| LOS24BF 移植归档（选择性拷贝，MANIFEST 校验全过） | `~/workspace/tvbox/work/LOS24BF-root/`、`~/workspace/tvbox/work/LOS24BF/` | 根目录 11 篇文档中 README 与 00-问题清单已读完，其余未读（见 tvbox 笔记 LOS24BF-文件地图与拷贝状态.md） |
| fxjl 过程文档 14 篇（201,572 B，md5 已登记于 notes/02） | `~/workspace/tvbox/work/fxjl-docs/` | 8 篇逐字读完；ANALYSIS/DECODE-MATRIX/OPTIMIZE/WIFI-BT-FIXED/WIFI-HOTSPOT-NOTES 未读完，SERIAL-PLAN 读前 60 行（E0014） |
| UniXNU 主仓库克隆（HEAD fdf81eaa，20 子模块，89 MB） | `~/workspace/tvbox/src/UniXNU/` | 核心文档已读清单见 E0010/E0012/E0013；子模块源码未系统读 |
| 本机启动文件样本 | `~/workspace/tvbox/work/LOS24BF/06-启动链CE_FLASH/`（losboot/los96/los4k/losdtb + cfgload/cfgload2） | 已解析镜像头（E0011） |

## 二、老板电脑上的材料（`D:\opoocode\X96max+`，2026-11-28 只读普查，E0014）

| 材料 | 位置 | 状态 |
|---|---|---|
| 移植全过程目录 | `fxjl\`（14 篇 .md + scripts\ 100+ 编号脚本 + work\ 各阶段日志 + LOSxq\） | .md 已拷回（见上）；scripts 与 work 未拷贝，需要时按名取 |
| 移植产物 | `LineageOS\`（boot/system/vendor 等镜像 + install/flash/rollback 脚本 + SHA256SUMS + README） | 仅列目录，未拷贝、未读 README |
| ODROID-C4 原始包 | `ODROID-C4\`（+ `ODROID-C4.rar`） | 仅列目录 |
| 工具箱 | `tools\`：AmlogicKitchen、apktool 3.0.3、jadx 1.5.6 + jadx-headless-mcp 0.7.1、Ghidra 12.1.4、platform-tools、build-tools 34、ripgrep 14.1.1、uber-apk-signer、search.cmd/ps1、3fc92-main.zip 等 | 仅列目录（E0014⑥） |
| 其他 | `usb\ce-fix.sh`、`usb-scripts\`（空）、`X96max+\`（box_info.txt、report-2026-11-19 AIDA 报告、x96-backup-full 已解开目录） | 仅列目录 |

## 三、外部材料

| 材料 | 位置 | 状态 |
|---|---|---|
| tvOS IPSW（如 AppleTV5,3 tvOS 26.6.1，5.27 GB） | 苹果 CDN 公开直链（F0007） | 未下载；阶段 4 前再下（注意时效与签名状态） |
| Mu-Silicium 上游 | `src/Mu-Silicium/`（2026-11-29 克隆，钉死 `30cadfb4`，5.0 GB，子模块全部定版，只读研读） | 已克隆（E0028）；`Silicon/` 逐文件枚举完成，F0010 残项关闭 |
| UniXNU 组织其他仓库 | UniXNU-sm8550-common / UniXNU-sheng 未克隆；**uefi-sheng 已克隆**：`src/uefi-sheng/`（2026-11-29，钉死 `4e782bdc`，4.2 GB，只读研读；仅 libspdm 测试脚手架 3 处子模块偏差，E0028 已登记） | uefi-sheng 为 WP0 研读主对象（notes/07 §3 阅读计划） |

## 四、2026-12-06 新增材料（本轮会话）

| 材料 | 位置 | 状态 |
|---|---|---|
| 工程报告（b89–b116） | `docs/reports/REPORT-tvos-x96maxplus-b89-b116.md` | 11 节 / 20 表，含表格化证据 |
| 上游贡献包（5 项） | `docs/upstream/UPSTREAM-CONTRIBUTIONS.md` | 每项含证据、diff 草图、可直接粘贴的英文 issue 正文 |
| 显示终局结论 | `docs/display/VERDICT-b116-b132.md` | **本轮最重要的一篇**：7 条实测事实 + 三条出路 |
| 显示移植计划 / 参考索引 / 源码分析 | `docs/display/HDMI-PORT-PLAN.md`、`HDMI-REFS.md`、`REFS-ANALYSIS.md` | 寄存器表、时钟/时序/PHY 值、两处模型纠错 |
| 第三方镜像对照（twilight） | `docs/display/TWILIGHT-IMAGE-ANALYSIS.md` | XNUPX 容器、双 APFS 注入层、cmdline、HFS+ `/private/var` |
| 本机厂商固件分析 | `analysis/vendor/`（`vendor-0.dts`、`env-strings.txt`、`README.md`） | 4 份 g12a DTB、`env.img` 提取、FIP/内核形态结论；大二进制不入库 |
| 工具 | `tools/`（9 脚本 + `uxcfg2-reference/`） | `preflight.py` 33 项、载荷构建/拼接、串口抓取、U-Boot 命令行控制 |
| 补丁脚本 | `patches/`（112 个） | 每轮一个，均支持 `--revert`；`patches/README.md` 有索引表 |
| 本轮会话记录 | `evidence/SESSION-2026-12-06.md` | b89–b132 逐轮表 + 6 条可复用结论 |
| 关键日志 | `logs/session-2026-12-06/`（8 份） | 稳定基线、复位只读、写复位挂死、帧缓冲探针、U-Boot 命令行 |
| 早期日志（未入库） | 项目本地 `D:\caogao\wp9\probeL1b*.log`（119 份） | 体量与脱敏考虑，按轮次索取 |
| 推送说明 | `PUSH.md` | 覆盖式/保留历史两种推送方式 |
