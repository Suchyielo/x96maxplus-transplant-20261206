# 交接文档 — X96max+ 移植（UniXNU 路线）

整理时间：2026-12-03 23:46。给接手的 AI：本文是冷启动入口，
细节一律以文内指向的项目文件为准（证据编号 E#### / 结论 F####）。

## 0. 一句话现状

阶段 3（iPadOS 用户态）已走到 launchd 全序完成：最新一轮
b23 真机启动 54 个 boot task、过 tzinit 与 dyld Cache sent、
出现 `Early boot complete`，MMC 累计读 52,224 次 /
6,171,634 块后静默收尾。剩两个问题：① 早期窗口偶发静默
停顿（b17/b19/b21 各一次、停点迁移；b20/b22/b23 全程通过）；
② 停顿的观测工具（驱动内看门狗）三轮未完全生效（见 §5）。

## 1. 目标与路线

- 盒子：X96max+（S905X3/SM1，4+32，板 Q5X3_141 V4.0）。
- 路线：UniXNU（UEFI→DarwinBoot→XNU）先跑通 iPadOS 17.7.11
  (21H461) 用户态（供体 iPad7,1 / A10X），再从零建 tvOS
  17.6.1 画像（目标 AppleTV6,2 / 同为 A10X）。
- 质量标杆（用户定）：优于 twilightxnu.dev（系统更新、
  逐项挑战其短板清单、证据编号、原生 MMC+真根卷）。

## 2. 启动链与介质

- TF 卡 Layer-1 cfgload 链 → payload FAT 卷 → DarwinBoot
  → XNU。拔卡即回滚；至今零 eMMC 写入。
- 卡图生产（现行模式）：在 lingling 本地以
  `card-b21-head.img` 为底，用纯 Python 脚本原位嵌套换核
  （head→p1 FAT32→UXBOOT.IMG→ramdisk→payload FAT→
  kernel.macho，同步重算 Android boot 图头 SHA-1 id）。
  脚本模板 `work/probeL1build/make_b22_head.py`（改 kernel
  钉值即得下一轮版）。写卡只写头图前 126,877,696 B
  （LBA 0..247807，GPT+p1），userdata 不动。
- 硬上限：uxboot 图 ≤ 54,908,928 B 才能启动（Probe K 实测）。

## 3. 关键定数（全部实测/验哈希）

- 内核谱系（均 51,163,136 B 量级）：kernel21 `4175bb0e…`
  （+DATA_MOUNT）；kernel22 `1e3ce766…`（+MesonMmc v1.11.1
  看门狗）；kernel23 `df379cd9…`（v1.11.2 三判别，当前）。
  本地归档 `work/probeL1/kernel16..23/`。
- 卷 UUID：OS 根 `04769D26-2CA0-4825-B443-E2E5F88300F2`；
  SystemOS 缓存 `8846FE78-2910-4297-AF97-D59BB6F8FC16`；
  Data `64C39613-5089-4773-814D-D29709CA3200`。
- Data 种子：2 GiB 版 `work/wp12c/data-seed-21H461-2g.dbr`
  （1,147,072 B / `8b88ad37…`）；走 RamBlock 稀疏 RAM 写
  路径（每启动易失，已验收的 bring-up 取舍）；8 GiB 版
  因 RamBlock 大图路径无持久存储而写拒绝（根因 notes/74）。
- 启动参数：`-v serial=3 debug=0x14e meson-mmc=3
  meson-mmc-root=1 -apfs_shared_datavolume`（末项 =
  keybag 旁路，已真机验证，F0078）。
- userdata 图 9,382,658,048 B / `fd43ee70…`；写卡前后
  只验其首 1 MiB（`2db8ba1a…ffe7`），全量验仅限新介质
  首写/异常后。
- 卡几何：总 61,081,600 块；p2 LBA 247808..18573311；
  备份 GPT myLBA=61081599。
- ADT：现行 packed 版 `work/b11/kernel.macho.adt-packed`
  （`5a5ed590…`，与 b11 版仅差 `/chosen/memory-map` 的
  `RAMDisk`→`PackedRAMDisk` 一名）。

## 4. 已关闭的问题（勿重开）

- 真根卷挂载、SystemOS 缓存挂载与 dyld 验收、BOOT_MANIFEST
  发布、Data 卷挂载、Data 可写（2 GiB 稀疏路径）、keybag
  FATAL（旁路参数）——均有真机证据（E0098–E0119）。
- 用户会话层：uid 501 会话/默认用户/前台用户、persona
  全套（System/Default/Personal + DONE UMD_INIT）已出现，
  与上游 UniXNU 自身资格边界同点（其
  scripts/check-provisioned-data.py 明示未及 SpringBoard）。

## 5. 当前卡点：静默停顿 + 看门狗（最重要）

- 停顿账：b17（bulk 16384，dyld 窗口）、b19（21504，
  fsck 窗口）、b21（30720，后期任务窗口）各停一次；
  b20/b22/b23 同图或同线全程通过至 Early boot complete
  后静默（该静默是"已静下来"还是同类停顿，未判）。
- 驱动是全轮询、无中断（源码已证）：停顿只可能在
  ① 锁等待 ② buffer->writeBytes 睡眠 ③ 上层不再发请求。
- 看门狗三轮经过：v1.11 独立线程版（b22）零行；
  v1.11.2（b23）加判别后实测：`wd thread entered` 出现
  1 次、`wd gate closed` 0 次、心跳 0 次——**线程进了
  入口，但第一圈 `IOSleep(5000)` 在十余分钟内从未返回**
  （机制未核；创建语义与门条件已排除）。
- stage 捎带（v1.11.2 新增）工作正常，且解释了 agent 的
  疑问：51 条 bulk 汇总全为 `w0s=0 w1s=4`——汇总点在
  源码中位于成功路径 CMD12 的 stageSet 之后、
  WriteBytes 之前（MesonMmc.cpp 约 1330/1360 行），
  1024 边界几乎全由 SystemOS 多块读触发，故恒为
  Cmd12；OS 窗口在那些时刻恰空闲。非"记录卡死"。
- **下一步（v1.11.3 预案）**：弃专用线程，心跳改
  `thread_call` 周期回调（与 IOSleep 不同的内核机制）；
  写代码前先查本地树头文件声明：
  `work/wp9-build/UniXNU/out/feeds/xnu-b7545ced/osfmk/kern/thread_call.h`
  与 `kern/clock.h`（新规：API 形参先查本地头）。
  兜底方案（agent 建议）：读完成路径内以
  mach_absolute_time 做 ~5 秒节流打印同一份 stage
  快照（盲区：读路径全冻时不打印，需与 callout 版
  二选一或叠加，叠加时注意 MMC-DIAG 计数门）。

## 6. 后续路线（停顿关闭后）

1. 显示：UEFI 无 GOP（`Failed to Locate GOP`，XNU
   `video base=0`）。先以 Slimbox/CoreELEC 的 meson
   OSD/VPP 初始化做 UEFI GOP 最小驱动（1080p 单缓冲），
   再谈 XNU 显示后端；之后 SpringBoard/backboardd。
2. WP12c-5 持久存储：TF 卡 p2 后约 21 GB 空闲作
   RamBlock store 窗口 + MesonMmc 后端实现
   `native_ufs_store_*` 回调（契约在 RamBlock 分叉
   `src/RamBlock-x96maxplus/`，notes/74）。
3. 阶段 4：tvOS 17.6.1 画像从零建（notes/26 已解剖
   AppleTV5,3 IPSW 作参照）。

## 7. 组件与接线（新 XNU 组件必查）

接线六处与 stamp 规则见 compact 摘要与 notes/48；
MesonMmc 源码正本在 lingling 的
`~/unixnu-build/MesonMmc-x96maxplus/MesonMmc.cpp`
（本地镜像 `src/MesonMmc-x96maxplus/`，改前先与 agent
侧哈希对谱系）。defconfig 现有 owner 旗标 7 项
（AUDIT/TRUST/CACHE_MOUNT/CACHE_STARTUP/CACHE_CARRIER/
BOOT_MANIFEST/DATA_MOUNT），UNION_SYSTEMOS 故意不开。
构建命令：`XNU_OWNER_DATA_VOLUME_UUID=64C39613-…` 导出后
`./unixnu build kernel -D ../UniXNU-x96maxplus`；
IPSW 已固化走 lingling 本地
`D:\caogao\IPSW\iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw`
（`c84ad24b…`），勿再依赖 CDN。

## 8. 工作方式（用户定规，接手必守）

- 执行分工：分析/构建验证尽量在便宜侧完成；lingling
  上的本地 agent 按任务书执行（每次调用要花钱）——
  本地能查清的问题不许留给执行轮。任务书：短的在
  聊天贴全文，老板手动转发；agent 不会来取。
- 在 lingling 上运行任何东西：先说明、经同意；
  文件放 `D:\caogao`，不用 C 盘；优先 PowerShell 7。
- 方法六条：逐字读参考、随手记关键信息、文件有
  规划、结论挂证据编号、无证据标"假设/未核"、开工
  前按文档名扫记录、有证据即更正并留痕。
- 防自证清单：`work/执行前检查清单-防自证清单.md`
  （含提速四条：API 先查本地头、产物本地生产、等待
  期并行备下两轮、一轮多问并书）。任务书出门前逐项过。
- 汇报纪律：列参考来源；末尾给近期预测（只预测最近
  几步、要详细、每条带依据、事后销账）；未核实明写
  "未核"；传输以远端哈希读回为准才算交付。
- 报告链：`wp9-说明.txt`（构建线，当前 331,152 B /
  `531e105e…`）、`probeL1-说明.txt`（启动线，当前
  217,817 B / `661c7088…`），只追加、保前缀链。

## 9. 两台机器上各有什么

### 9.1 Muse 的 VM（Linux，Tailscale 名 `muse`，[redacted-ip]）

角色：分析、源码编辑、卡图/种子制作与验证、档案保管。
**没有** XNU 构建工具链（不能编内核），**没有**串口与盒子
连接。/tmp 是 512 MB tmpfs（大文件一律放 workspace 磁盘）；
VM 会被平台替换，/tmp 与 known_hosts 会丢，`~` 持久。

- 项目根 `~/workspace/X96max+-transplant-appletv/`（约 69 GB）：
  - 根文档：README / AGENTS / METHOD / PLAN / DECISIONS /
    INVENTORY / PORTING-RECORD（续至 169）/ HANDOVER（本文）。
  - `notes/` 至 79 号；`evidence/`、`findings/` 为与 tvbox
    项目共用的登记副本指针，正本见下条 tvbox 项目。
  - `src/`：UniXNU-x96maxplus（设备仓）、UniXNU-s905x3-common、
    MesonMmc-x96maxplus（驱动源码正本镜像，现 v1.11.2 /
    `a031cab5…`）、RamBlock-x96maxplus、ArmCpu-x96maxplus、
    uefi-x96maxplus、Mu-Silicium、uefi-sheng。
  - `work/wp9-build/UniXNU/`：UniXNU 上游本地克隆（**与
    lingling 构建树不完全一致**，改文件给 lingling 前必须
    先对哈希谱系）；其 `out/feeds/xnu-b7545ced/` 内有 xnu
    源码与头文件（`osfmk/kern/thread_call.h`、`kern/clock.h`
    等，查 API 声明用）。
  - `work/ipsw/`：iPadOS 17.7.11 IPSW 原件（6,835,124,840 B /
    `c84ad24b…`）；`work/ipsw/sysos.dmg`（SystemOS 解出件）、
    `work/ipsw/extract/j120ap.adt`（原厂 ADT）。
  - `work/wp12c/`：userdata 制作/验证工具
    （make_userdata.py、verify_userdata.py）、两颗 Data 种子
    （8 GiB 版 `data-seed-21H461.dbr` 1,077,376 B /
    `b8bfae43…`；2 GiB 版 `data-seed-21H461-2g.dbr`
    1,147,072 B / `8b88ad37…`，现行）、解码后的 OS 原始卷
    `os-uuid/os.raw`。
  - `work/probeL1/`：各轮串口日志原件（probeL1b11..b23，
    最新 b23 = 89,214 B / `7ee6fa67…`）、各轮任务书、
    `kernel16/`…`kernel23/` 内核归档（macho+json，
    kernel23 = `df379cd9…`）。
  - `work/probeL1build/`：payload 制作/验证脚本对
    （make_payload_bXX.py / verify_package_bXX.py）、
    各轮 kit 存档、现行换核脚本 `make_b22_head.py` /
    `make_b23_head.py`、`assemble_uxboot.py`。
  - `work/b11/`：各轮卡头图（card-bXX-head.img，
    134,217,728 B/张，b21 头图是现行换核底图）、GPT 头/
    备份块、ADT 生成器 `make_adt_b11.py`、原位换 uxboot
    脚本 `swap_head_uxboot.py`。
  - `work/fatvenv/`：pyfatfs 虚拟环境（包验证必须用它的
    python 跑）。
  - `work/mesonmmc-versions/`：MesonMmc 各版源码存档
    （v1.7.1…v1.11.2）。
  - `work/执行前检查清单-防自证清单.md`：出门前检查单。
- `~/workspace/tvbox/`（约 3.8 GB）：原始备份只读区 `bf/`、
  `evidence/EVIDENCE.md`（至 E0124）、`findings/FINDINGS.md`
  （至 F0078）、Slimbox/CoreELEC 备份包（未解压）、
  `work/proxy_connect.py`（Tailscale SSH 代理脚本调优版）。
- `~/.ssh/id_ed25519`：连 lingling 的密钥（公钥在 lingling
  的 `C:\ProgramData\ssh\administrators_authorized_keys`）。
- 环境：Python 3.12.3；git、aarch64 交叉 gcc 在；clang/lld
  在（EDK II 本地构建用，LLVM 18.1.8）；`mkfs.fat`/`sgdisk`/
  `mtools` 缺失且 apt 不可用——FAT 操作一律走项目自带
  纯 Python 工具，不要试图装包。

### 9.2 老板的电脑 `lingling`（Windows 11 + WSL + 黑苹果三系统）

角色：XNU 全量构建、写卡、串口采集、macOS 专属工序。
以下据历轮 agent 报告与只读核查整理（最近 2026-12-03）。

- 硬件：Ryzen 5 5600 / 16 GB / RX 6700 XT；C 盘系统 SSD
  （358.8 GB），D 盘 USB 盒 SSD（385.7 GB，NTFS，卷标
  "新加卷"，macOS 下只读挂载）。Tailscale [redacted-ip]，
  账号 [redacted]@gmail.com。
- Windows 侧：
  - `D:\caogao\wp9\`：工作总目录。内有各轮产物
    （card-b21/b22/b23-head.img、kernel16–23 归档件、
    `probeL1-说明.txt`
    启动线报告 217,817 B、各轮 *-result.txt 与日志）、
    换核脚本 make_b22/b23_head.py、交付的源码文件
    （MesonMmc-v1.11.x.cpp 等）、7-Zip 在
    `C:\Software\7-Zip\7z.exe`（不在 PATH）。
  - `D:\caogao\IPSW\iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw`
    （与 VM 侧同哈希）：构建已固化走此本地文件
    （UNIXNU_IPSW），勿依赖 CDN。
  - `D:\opoocode\X96max+\fxjl\`：老板自己的移植档案
    （100+ 脚本与记录，已全读，见项目 E0015）。
  - PowerShell 7 在 `C:\Program Files\PowerShell\7\pwsh.exe`，
    优先于自带 5.1。
- WSL2（Ubuntu 24.04.5，装在 `D:\wsl\Ubuntu-24.04`，
  默认用户 root）：
  - 工具链 `/opt/unixnu-linux`（clang-24 等）。
  - 构建布局 `~/unixnu-build/`：`UniXNU`（构建树）、
    `UniXNU-x96maxplus`（设备仓）、`UniXNU-s905x3-common`、
    `ArmCpu-x96maxplus`、`RamBlock-x96maxplus`、
    **`MesonMmc-x96maxplus/MesonMmc.cpp`（驱动源码的
    真正正本，设备仓 local.toml 指向此处；构建树内的
    `UniXNU/drivers/MesonMmc/` 只是同步目标）**，
    同目录有 `MesonMmc.cpp.v110bak` 备份。
  - 基准脚本正本在源仓 `UniXNU/scripts/
    build-xnu-4k-baseline.sh`（构建时同步入 out/tree；
    现行哈希 `446e5b99…`）。
  - defconfig 现有 7 项 owner 旗标（见 §7），
    `.r25bak`/`.r26bak` 备份在侧。
- macOS 侧（双启动黑苹果，用户手动切换）：
  - 操作员家目录 `/Users/yang`；种子工具包
    `~/caogao-seed/data-seed-tools/`（含
    `drivers/DarwinBoot/Test/packed_ramdisk.py`），
    会话脚本在 `~/caogao-seed/scripts/`。Data 种子制作
    与 2 GiB 收缩均在此完成（hdiutil/diskutil APFS）。
- 外设：CH340 串口 = COM5（只接 TX/RX/GND 三线，
  **绝不接 3.3V**）；TF 卡经读卡器为 Disk 2
  （序列号 121220160204，31,273,779,200 B）。
- **当前介质状态**：TF 卡内是 b23 头图（已按规程在
  b23 结束后拔卡，盒子处于拔卡状态，插回原系统可
  正常用）；userdata 区内容未动。

### 9.3 接入姿势（细节在 `~/TOOLS.md`）

- Muse VM 是 tailnet 纯客户端，不能被反向连接；
  文件交付只能 Muse 主动 SCP 推送，或走老板的
  Google Drive 中转（大文件首选，VM 直下
  `drive.google.com/uc?export=download&id=…&confirm=t`）。
- SSH/SCP 可靠姿势：显式 `-i ~/.ssh/id_ed25519
  -o IdentitiesOnly=yes -o ProxyCommand=python3
  /tmp/proxy_connect.py %h %p`（脚本先从
  `~/workspace/tvbox/work/proxy_connect.py` 拷到 /tmp；
  不要用 ssh 别名）；SCP 加 `-O`；远端输出 GBK 需转码；
  远端验哈希用 certutil。中断的 SCP 会在 lingling 侧
  留孤儿 `scp.exe` 锁文件，需按 StartTime 找进程杀掉。
- **红线**：在 lingling 上跑任何东西，先向老板说明并
  经同意（逐次同意，不是一次性授权）；这也是本地
  agent 的工作前提。

（更正 2026-12-04，接手 agent 现场核出：`wp9-说明.txt`
  构建线报告 331,152 B / `531e105e…` 在 `D:\caogao\` 根目录，
  不在 `wp9\` 子目录；`probeL1-说明.txt` 所在目录未特别指出，
  按原记录标未核。）

## 10. 一轮怎么跑（操作手册）

1. 改源码（VM 侧 `src/` 镜像）→ 机械校验（计数、括号、
   格式参数目数、调用点↔定义元数）→ 版本存档
   `work/mesonmmc-versions/`。
2. 写构建任务书（短的聊天贴全文）+ 源码附件，老板
   落盘 `D:\caogao\wp9\` 并转发本地 agent。
3. agent 换源（正本在 WSL `MesonMmc-x96maxplus/`）、
   构建、过验收门、归档新 kernelN，报告追加
   `wp9-说明.txt`，新内核经 Drive 链接回传，VM 侧
   下载验哈希归档 `work/probeL1/kernelN/`。
4. VM 侧由上一轮换核脚本改钉值生成 `make_b<N>_head.py`，
   本地以 `card-b21-head.img` + kernelN 预跑出期望哈希。
5. 生产+写卡+启动任务书（一段式）+ 脚本附件转发；
   agent 本地生产（哈希对钉值）→ 写卡（只写前
   126,877,696 B，前后验 userdata 首 1 MiB）→ 插卡
   上电被动采集（900 秒上限/300 秒静默收尾）→ 拔卡。
6. 日志原件回传，VM 侧验哈希入 `work/probeL1/`，
   逐项判读、登记 E/F、PORTING-RECORD 续记、预测销账。

## 11. 未核清单

- IOSleep 在 kernel_thread_start 线程中不返回的机制。
- Early boot complete 后静默的性质（静止 vs 停顿）。
- GPU Mali-G31 MP1/MP2 最终定性；串口 RX 定义。
- Slimbox 备份包未解压；S905X3 无公开 TRM（以厂商头
  + 主线 Linux meson-gx-mmc 双源替代）。
