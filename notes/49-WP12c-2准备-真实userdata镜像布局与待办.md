# notes/49 WP12c-2 准备：真实 userdata 镜像布局与待办

> 用途：WP12c-2（在 lingling 上构建 ≈8.74 GiB 的真实 userdata
> 镜像并写卡）开工前的本地准备汇总。设计依据 notes/46；
> 本篇只记已量到的数与已定的布局，未量到的明写未核。
> 2026-12-01 晚，kernel8 等待期间由 Muse 在本机 IPSW 副本上测得。

## 已量到的数（本机 IPSW 副本，zip 目录 + 解剖记录 E0038）

- IPSW 内 `044-76040-038.dmg`（OS）：文件 5,157,406,069 B，
  解码 raw = **6,077,580,800 B**（2026-12-01 夜更正，E0068：
  块记录扇区和 / dmg 内 GPT 声明 / NXSB 容量三源一致；
  本篇初稿的 12,155,163,136 B 沿袭 notes/46 解剖期错误数字，
  约 2 倍）。1 MiB 对齐后 6,078,595,072 B（余数 1,014,272 B
  ——窗口 size 字段记 raw 原值，见 notes/54 已定；**更正
  2026-12-01：余数原记 1,514,752 B 系算术错误，
  6,078,595,072−6,077,580,800=1,014,272；对齐值与总量不变**）。
- IPSW 内 `044-76034-038.dmg`（Cryptex1,SystemOS）：**裸 APFS
  容器**（无 UDIF/GPT），文件即 raw = **3,303,014,400 B**
  （恰 1 MiB 整倍，E0068 复核）。
- userdata 镜像总量 = 1 MiB 清单区 + 对齐后 OS 窗口 +
  SystemOS 窗口 = **9,382,658,048 B ≈ 8.738 GiB**。
- **卷 UUID 已实测（E0068）**：OS 卷（DawnUpdate21H461.…OS，
  oid 1026）= **04769D26-2CA0-4825-B443-E2E5F88300F2**；
  SystemOS 卷（…SystemCryptex，oid 1026）=
  **8846FE78-2910-4297-AF97-D59BB6F8FC16**。读法：APSB 块
  偏移 240 处 16 B（偏移由整块转储实证）；两值与 owner
  补丁硬编码常量逐字节互证。root-matching 与 WP12c-3 两
  钩子的 UUID 输入就此齐备，下文待办 1 销账。
- **卡容量已实测**（L1a 报告 E0067）：Disk 2 / 29.13 GB
  （Windows 口径 ≈ 27.13 GiB）。整卡需求 ≈ 8.86 GiB
  （userdata 8.738 GiB + 120 MiB FAT + GPT），**装得下，
  余约 18.3 GiB**（随 E0068 尺寸更正）。
  「卡容量未核」项就此销账。

## 布局（沿 notes/46，窗口顺序由驱动发布规则决定）

- 卡 GPT：p1「BOOT」FAT32 120 MiB（启动链四文件，同 L1）；
  p2「userdata」= 上述镜像（清单头 1 MiB；窗口自 0x100000 起
  1 MiB 对齐：SystemOS 与 OS 两窗，清单内顺序与发布顺序
  SystemOS 先、OS 后由驱动处理，镜像只管字节布局）。
- 镜像制作在 lingling 做（IPSW 在那边解压出 OS/SystemOS raw
  后按清单格式拼装）；Muse 侧先产出制作器脚本并用微型
  镜像（L1 已验的那套 make_micro_userdata 的真实版）自检：
  清单哈希、窗口边界、512 B LBA 几何的 GPT 扫描兼容性已在
  L1 的微型镜像上验过同一代码路径（待 L1b 真机确认）。

## 待办与未核

1. ~~**OS 卷 UUID（root-matching 用）未取**~~ **已销账
   （E0068）**：实测值见上文已量到的数。原计划的
   NXSB→checkpoint→omap→APSB 遍历未用上——容器内只有一个
   卷，APSB 直读即可；偏移 240 的读法另有补丁常量互证。
   生态侧佐证仍记：gtaxllte 设备记录载有「NativeDwMmc 发布
   SHNGROOT 窗口、XNU 按 root-matching UUID 挂 OS 卷达
   load_init_program」的同构成功先例（docs 设备记录，
   非我方实测）。
2. ~~窗口 size 字段语义（raw 原值 vs 对齐值）对 RootLayout.h
   原文定（见上）~~ **已销账（notes/54）**：size 记 raw 原值，
   偏移 1 MiB 对齐，image_bytes 记最终 cursor（本轮
   9,382,658,048 B）；上游 userdata.py 与两份解析器原文一致。
3. WP12c-3 的 owner-root 补丁选取与 MesonMmc 侧
   native_verified_block_* 钩子：另篇（notes/46 §6 遗留），
   与 WP12c-2 并行准备。
4. lingling 侧前置：老板手动下载 IPSW 至 `D:\caogao\ipsw\`
   （链接已给，2026-12-01 18:06）；解压与拼装的磁盘占用
   ≈ IPSW 6.8 GB + raw 约 9.4 GB + 成品 8.74 GiB，
   D 盘空间在开工时由 agent 先报（未核）。
