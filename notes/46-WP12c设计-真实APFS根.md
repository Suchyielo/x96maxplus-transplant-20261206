# 46 WP12c 设计：真实 APFS 根（2026-12-01）

> 用途：Stage 3 最后一闸的设计稿。喂 WP12c 各轮次任务书与
> 老板决策（介质选择）。输入：docs/concepts/userdata.md、
> boot-chain.md、security.md（pin 版逐字读）、BuildManifest
> 实测、IPSW 尺寸实测、本机 DTB 控制器节点实测、K5 证据
> （E0065/F0056）。

## 1. 目标与判据

把根从桩盘换成 IPSW 原生的 APFS 系统：XNU 经原生块设备读到
userdata 镜像 → 匹配 OS 卷 UUID → 挂载 System + SystemOS
cryptex → 过根认证 → 启动 launchd。分级判据：(i) 原生驱动
发布整盘与窗口 media；(ii) Got boot device 指向真实 OS 卷；
(iii) 过 `rootvp not authenticated`（K5 的终点线）；
(iv) launchd 起来（Stage 3 完成线）。

## 2. 生态模型（上游文档原文要点）

- **userdata 分区**：原生存储上一块分区，头部 4,096 B 的
  `SHNGROOT` 清单（padded 到 1 MiB），窗口自 0x100000 起、
  1 MiB 对齐：`OS` 窗口 = IPSW 的 OS 镜像原始盘字节；
  `SystemOS` 窗口 = Cryptex1,SystemOS 原始镜像。镜像逐字节
  复制，不改动。
- **根匹配**：ADT `/chosen/root-matching` =
  {IOProviderClass=IOMedia, IOPropertyMatch{UUID=OS 卷 UUID}}
  （与 WP12b 的 fallback 是两条路，本轮走正路；工具链有
  root-match 注入路径，notes/35 已录）。
- **发布链**：原生块驱动发布 userdata 分区 → 分区方案发布
  卷 → XNU 按 UUID 匹配挂载（boot-chain.md §5）。
  SHNGROOT 的内核侧消费者不在主仓（工具链只有构建器
  userdata.py）——窗口发布逻辑应在各原生驱动仓内
  （NativeEmmc/NativeUfs），WP12c-1 取其源码确认分工。
- **Data 卷**：来自载荷内的 packed Data 种子（RamBlock，
  >2 GiB 时只留非零页）；持久写回落到 userdata 分区尾部
  窗口。本轮先只读/最小种子，持久化后置。
- **根认证**：security.md 的 owner-root 体系——内核配置
  `XNU_OWNER_ROOT_AUDIT/TRUST`、`XNU_VERIFIED_ROOT_PROBE`
  + `offline-owner-root-*` 补丁系列（主仓 patches/xnu/，
  我方当前 63 补丁**未含**）+ 可选 kits/VerifiedRoot 策略包；
  elden 记录另有 /chosen/system-volume-auth-blob（root_hash
  导入）一线。K5 的 panic 点正是这道门。

## 3. 我方实测输入（2026-12-01 本地实测）

| 项 | 值 |
| --- | --- |
| OS 镜像 | 044-76040-038.dmg（UDIF），解码后原始盘 **6,077,580,800 B（5.66 GiB）**（2026-12-01 更正，E0068：块记录扇区和/dmg 内 GPT/NXSB 三源一致；原记 12,155,163,136 B 系解剖期测量错误，约 2 倍，出错环节未核明） |
| SystemOS | 044-76034-038.dmg 是**裸 APFS 容器**（无 UDIF/GPT），原始 **3,303,014,400 B（3.08 GiB）**（E0068 复核） |
| userdata 镜像总量 | **9,382,658,048 B ≈ 8.738 GiB**（1 MiB 清单 + 两窗口 1 MiB 对齐；2026-12-01 随 OS 尺寸更正，E0068） |
| 介质候选 | 新 TF 卡 32 GB（SD 口）或 eMMC 32 GB |
| SD 控制器 | sd_emmc_b @ **0xffe05000**，reg 0x800，IRQ SPI 190，compatible `amlogic,meson-mmc-sm1`（本机 DTB 实测） |
| eMMC 控制器 | sd_emmc_c @ **0xffe07000**，IRQ SPI 191，8-bit/HS200 |
| board.toml | **无** [userdata] 段、无 root-match（本轮新增） |
| 内核 | kernel6 无 owner-root 补丁/配置（本轮新增 → kernel7） |

DRAM 约束复核：真实根**不可能**走 RamBlock（8.74 GiB 镜像、6.08 GB OS 窗口 >
3.94 GiB DRAM、> 2 GiB RamBlock 上限）——原生驱动是唯一路，
这也是 WP12b 桩根与 WP12c 的本质分界。

## 4. 缺口与工作包拆分

- **WP12c-1 Meson MMC 的 XNU 块驱动（长杆）**：生态无 Meson
  存储驱动，我方首创。形状照 NativeRamBlock/NativeEmmc：
  IOBlockStorageDevice 子类 + 整盘 IOMedia + SHNGROOT 窗口
  发布。范围先 **SD 口（sd_emmc_b）只读**：卡初始化（CMD0/8/
  ACMD41/2/3/9/7）、PIO 或简单 DMA 读、1/4-bit 起步。
  参考源（待取）：Linux meson-gx-mmc.c、U-Boot Amlogic SD
  驱动、SM1 寄存器手册摘录；先用 WP12b 的桩盘级小镜像在
  SD 分区上做驱动探针（复用 NRB 式插桩思路），再上真镜像。
  DTS 需新增 sd 节点（我方 DTS 当前无 mmc 节点）。
- **WP12c-2 userdata 镜像构建**：上游 `unixnu userdata`
  步（Linux 走 scripts/unixnu/udif.py 流式解码 12 GiB，
  注意 VM 6 GB RAM 必须流式；在 lingling WSL 或 VM 落盘
  构建）→ userdata-root.img + 报告（窗口偏移/哈希/OS 卷
  UUID）。写入新卡的 userdata 分区由 agent 在 PC 侧原始
  写入（不用 fastboot——我方 fastboot 锁定；卡分区表：
  p1 FAT 载荷（现有链不变）+ p2 userdata 原始区）。
- **WP12c-3 内核轮（kernel7）**：补 offline-owner-root-* 系列
  + XNU_OWNER_ROOT_* 配置（照一条已证实板的选型抄，
  alioth 记录为首选参照）+ [userdata]/root-match 进
  board.toml 与 ADT 生成（root_match_volume_uuid =
  WP12c-2 报告的 OS 卷 UUID）。
- **WP12c-4 Data 种子**：载荷步的 Data 种子输入（上游
  payload 工具链）；首启最小可用种子，--skip-setup 与否
  到时按工具链选项定。
- **WP12c-5 首启探针**：新卡一启多验（驱动发布、窗口、
  UUID 匹配、认证、挂载分级判读）。

## 5. 介质决策（2026-12-01 老板拍板：现卡续用）

**决定：就用现有 TF 卡试**（老板判断此前故障更像读卡器问题——K2 的 CBW 签名与 K5 的 Full Repair Needed 都发生在 PC 侧经读卡器写入时，与此判断相容）。配套措施：① WP12c-2 写大镜像时 agent 尽量换读卡器/USB 口；② 写后**全量回读 sha256** 与镜像报告值对死（工具链报告含 image_sha256），回读不合即读卡器/链路问题坐实、停手报告；③ 卡容量已实测 29.13 GB（L1a，E0067），镜像更正后仅 8.74 GiB + FAT，余量充足（E0068）。

以下为原建议存档：

SD 口先行：整链条留在 Layer-1（拔卡回滚）、零 eMMC 写入、
与现有 cfgload 载荷同卡共存；代价是速度慢（首启读数 GB
级数据会慢，但判读不受影响）。eMMC 待 SD 路跑通后作为
性能轮再议（写 eMMC 属高风险变更，另行确认与回滚方案）。
**需老板拍板：买一张新 32 GB TF 卡**（现卡两度故障，
K5 记录在案）。

## 6. 未核清单

- ~~SHNGROOT 窗口发布的驱动/方案分工~~ **已核（见 §7）**；
- owner-root 在 iPadOS 17.7.11 配置下的确切选型（对
  alioth 记录的补丁/配置逐项抄前先核 XNU 版本差：对方
  记录多为更新版本，补丁适用性逐条验）；
- system-volume-auth-blob 是否为我方必需（elden 线与
  owner-root 线的关系）；
- APFS 容器在窗口 media 上的方案发布细节（IOApplePartition
  Scheme/APFS 驱动对窗口的期望属性）。

## 7. WP12c-1 准备结果（2026-12-01，参考源码已取至 work/wp12c/refs/）

取源：ShengUfs（官方）、NativeUfs-alioth、NativeEmmc
（均浅克隆）+ Linux meson-gx-mmc.c（1,392 行，本机控制器
同族参考）。

- **窗口发布分工已定**（ShengUfs/RootLayout.h 逐字读）：
  **原生驱动全包**——在整盘 GPT 里按名找 `userdata` 分区 →
  读分区首块的 SHNGROOT 清单并校验（前 4,064 B 的 SHA256
  对清单尾字段、窗口边界/重叠/命名、flags：block_size=512
  且 flags bit0=1 才是窗口；v2 的 4096/flags=3 是内核自读
  对象、不发布）→ 逐窗口发布块 media。发布顺序有纪律
  （RootPublication.h）：**SystemOS 先行、OS 殿后**，
  prepare→validate→schedule→start→wait，失败关停。
  其上再由 APFS 容器方案在 OS 窗口上发布卷、按 UUID 匹配。
- **可复用资产**：RootLayout.h/RootPublication.h 是跨驱动
  共享的"生产解析器"，适配面只剩一个主机读原语
  （hostRead4k）。我方驱动照此结构：Meson 主机适配 +
  共享解析/发布头。NativeEmmc.cpp 同样自带 SHNGROOT 解析
  （MMC 族单文件驱动的成例，寄存器块不同、协议同）。
- **我方适配点（新发现）**：共享解析器按 **4096 B LBA**
  写死（UFS 几何：GPT 头/项检查、READ(10) 范围）。SD/eMMC
  是 512 B LBA——移植时须把几何参数化（GPT 按本机单位
  解析），清单本身是字节偏移、无单位问题。卡上 GPT 布局
  相应定为：p1 FAT（现有启动链）+ p2 名 `userdata`。
