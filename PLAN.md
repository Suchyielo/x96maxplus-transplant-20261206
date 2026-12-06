# 计划（PLAN）：向 Apple TV 前进的阶段路线

- 制定：2026-11-28。依据：F0001、F0006–F0012；UniXNU bring-up 的 Stage 定义（E0012）。
- 总原则：先取证、后动手；每阶段有验收门（gate），不过门不进下一阶段；所有上机实验先串口、先回滚方案、先经老板确认写操作。

## 阶段 0：基线取证（进行中）

目标：把本机启动链与硬件输入摸到 UniXNU `steps.md` 第 1 步要求的程度（硬件清单 + 缺失输入清单）。

- [x] 两轮网页/仓库取证（F0006–F0010）
- [x] fxjl 全过程复盘（F0012；本机 bootm 两条 AArch64 先例、cfgload 唯一通道）
- [x] **2026-11-29 串口只读采集**：冷启动全日志、printenv 全文、bdinfo、mmc/fat 清单、`help bootm/booti/bootefi/fastboot`（清单：tvbox `notes/串口采集清单-20261129.md`）——已完成（E0016/E0017，F0013/F0014；其后又完成 fastboot 三轮 E0018–E0020 与第 1 层探针 A/A2/B，E0021–E0023）
- [x] 补 Mu-Silicium 上游仓库 `Silicon/` 目录核对（F0010 未闭合项）——已以多源枚举方式补核（E0024：官方 layout 文档 + uefi-sheng 分叉仓库结构 + 两块不同厂商 board.toml 的包枚举一致只有 Silicium/Qualcomm/MediaTek）；逐文件清单留待阶段 1 引入 Mu-Silicium 时直查
- [ ] 复核 GPU 到底 MP1 还是 MP2（F0006 待复核项；E0025 已提取 DTB gpu 节点——无核数字段，未能据此终定；仍待 kbase 侧证据）
- [x] 汇总《硬件输入表》：内存图（各保留区）、GIC/定时器、中断、eMMC 控制器与分区几何、HDMI/VOP 显示路径、PHY/MAC、SDIO Wi-Fi——每项注明来源（DTB/串口日志/备份文件）——已成文 `notes/05-硬件输入表.md`（E0025）

**验收门**：硬件输入表每项都有证据编号；串口日志原件归档。

## 阶段 1：UEFI 固件（UniXNU Stage 1）——本项目最硬的一段

目标：在 S905X3 上得到一个能进 shell/菜单、能被 bootm 送进去的 Mu-Silicium 固件。

- 新建 SoC 平台：Mu-Silicium 无 Amlogic（F0010），需从零做 Amlogic 平台包（内存图、RAM 管理、时钟/电源、eMMC 驱动、串口、GOP 或帧缓冲交接）——参考 Qualcomm/MediaTek 的 Silicon 包结构与 Tow-Boot/主线 U-Boot 的 odroid-c4 支持代码（FIP 闭源件问题见 F0008）。
- 备选/垫脚路线（先验证再定主攻方向，均为假设待评估）：
  - 用主线 U-Boot（odroid-c4）自带的 EFI 子系统当 Stage 1 的垫脚（Tow-Boot 注明其 UEFI boot “problematic”，程度待实测）；
  - 先不追求完整 Mu-Silicium，只求一个最小 EDK2 固件能被 cfgload→bootm 送入并在串口出字。
- 打包形态沿用已验证通道：Android 镜像（头 v0 有 CE 先例，F0012）经 CE_FLASH/SD 的 cfgload 链 fatload→bootm；DTB 预载 0x1000000 的做法已验证可控。
- **2026-11-29：阶段 1 范围书已成文 `notes/06-阶段1范围书-Mu-Silicium平台与最小FD.md`**——最小平台包构成（自写只限 SEC 入口/内存图/串口/板级配置，余皆复用 Mu 通用件）、构建主机定 lingling、工作包 WP0–WP6 与每包验收门、风险关闭表。备选路线评估结论：主线 U-Boot EFI 垫脚**不取**（写 bootloader 分区违背可回滚原则、且承接不了阶段 2 的 Mu 契约链）；"最小 EDK2 出字"与"完整 Mu 平台"合并为"Mu 布局 + 最小内容"。下一步 = WP0 拉取清单（Mu-Silicium 上游 + uefi-sheng 参考仓，来源/commit 钉死）单独报老板批准。

**验收门**：串口出现固件输出（shell 或 UniXNU 应用界面），且不改动现有可启动系统（全程 SD/CE_FLASH 可回滚）。

- **2026-11-30：阶段 1 完成（E0032/E0033、F0023/F0024）。** WP0–WP5 全部走完：探针 C 两轮——第一轮 SEC 跑通内存初始化、止步 FV 解压（根因 = PlatformPeiLib 桩漏发 FV HOB，已修复）；第二轮 SEC → FV 解压 → DxeCore → 24 个 DXE 驱动 → BDS 全程跑通，验收门达成且超出（门只要求出字）。工作包剩 WP6（UniXNU 模块进 FD）属阶段 2 入口，见阶段 2 节。

## 阶段 2：UniXNU 应用与 DarwinBoot（Stage 2–4）

- 建 `UniXNU-s905x3-common` 仓库（soc.toml、dts/s905x3.dtsi、configs、patches/xnu/series、kits 平台 ops）与 `UniXNU-x96maxplus` 设备仓库（board.toml、feeds.toml、porting 记录、AGENTS.md），结构照 UniXNU soc-support.md §3 与 examples/device 模板。
- 解决 F0012 遗留交接问题：~~BootShim 的 FD 基址/大小与本机内存图不冲突~~（已定：FD_BASE=0x40000000、8 MiB，见 notes/04）；/chosen initrd 属性交接（已定案，E0022/F0019：bootm 在 OS_PREP 阶段写 /chosen 的 linux,initrd-start/end，交接成立，无需替代方案）。
- 目标里程碑：串口出现 `UNIXNU:` 行 → `DARWINBOOT:` 行。

**验收门**：DarwinBoot 能加载一个测试 kernelcache 并走到内核入口（Stage 5 门前）。

- **2026-11-30：阶段 2 完成（E0034–E0044、F0025–F0035）。** 前半 WP6 四轮收官（载荷链全通）；后半探针 E 三轮收官——里程碑 4 达成：DarwinBoot 真机完整校验 iPadOS 内核并交接（交接后异常 EC 0x0E 属阶段 3 首题，判别设计见 notes/18 §4）。阶段 3 定界已成文 notes/17（WP7–WP12 草案）。

## 阶段 3：XNU 内核到用户态（Stage 5–7）——先 iPadOS/iOS profile，后 tvOS

- 先用**现成 profile**（iPadOS 17.7.11 等）打通全链（profile 是现成的，能把变量减到最少）；存储走 eMMC 块设备驱动、root 与 Data 卷按 UniXNU concepts/payload、userdata 文档。
- 显示先走 GOP 帧缓冲（GopFramebuffer 组件；本机固件若能保住 HDMI 帧缓冲，这是最短路径），输入先串口/网络，遥控（CEC/红外）后置。

**验收门**：进入用户态（哪怕单用户/最小服务集），串口日志完整归档。

## 阶段 4：tvOS profile（Apple TV 形态本体）

- 新建 tvOS OS profile：IPSW 已确认可公开下载（F0007，如 AppleTV5,3 的 tvOS 26.6.1）；工作 = XNU 补丁系列适配 + prelink ABI + tvOS 特有服务（TV 界面、遥控输入、媒体栈）在 UniXNU 框架下的取舍。
- 这是上游从未做过的工作（F0007），工作量未评估——阶段 3 打通后先做一次专门评估再定排期。

**验收门**：tvOS 用户态启动并出画面（帧缓冲即可）。

## 阶段 5：子系统补齐（按 PORTING-RECORD 领域逐项）

顺序建议（按“电视盒子可用性”排序）：显示直通/HDMI 音频 → 有线网络（RTL8211F+MAC，文档无先例，F0010）→ GPU（Mali-G31 自研驱动；同代 G52 先例只到内核层，F0010）→ 遥控（CEC/红外）→ Wi-Fi/蓝牙（RTL8822CS）→ VPU 硬解（XNU 侧预期最难，可能长期缺失，先以软解/低码率定位）。

## 风险与现实预期

- 性能定位是 Apple TV HD（A8）档且 GPU 更弱（F0006）：即使全链打通，也是“能跑起来、能看低码率内容”的研究成果，不对标 Apple TV 4K 的体验。
- 最长板是阶段 1（UEFI 从零）与阶段 5 的 GPU/VPU；最短可验证里程碑是阶段 0 完成 + 阶段 1 的“固件出字”。
- 日常主力系统（LineageOS 优化或换系统）是另一条线，不在本项目范围；本项目不承诺时间表，只承诺证据与进度可见。
