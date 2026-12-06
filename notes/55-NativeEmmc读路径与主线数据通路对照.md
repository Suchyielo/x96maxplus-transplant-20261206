# 55 · NativeEmmc 读路径与主线 Meson 数据通路对照（为 v1.6 修法取证）

目的：回答三个问题——(1) NativeEmmc 读布局用 CMD17 逐块还是 CMD18
多块、发不发 CMD12、完成判据是什么；(2) 主线 meson-gx-mmc.c 的数据
通路（CFG 编码、块计数、CMD12、相位、STATUS 清法与含义）与我们
MesonMmc.cpp 的 sendCommand/findLayout 逐项差异；(3) ShengUfs 的布局
读取做法。背景故障形态（E0078/E0082/F0062/F0063）：暖路径 CMD17 读
LBA1 有时签名错有时对；CMD18 读 LBA2（GPT 条目 32 块）CRC 不符；
实测完成状态恒 status=0x1ff2000、spin=0。

## 已读范围（逐字读，除注明外）

| 文件 | 范围 |
|---|---|
| `src/MesonMmc-x96maxplus/AGENTS.md` | 全文 1–35 |
| `src/MesonMmc-x96maxplus/MesonMmc.cpp` | 全文 1–1033 |
| `work/wp12c/refs/NativeEmmc/NativeEmmc.cpp` | 全文 1–1505 |
| `work/wp12c/refs/meson-gx-mmc.c` | 全文 1–1392 |
| `work/wp12c/refs/meson_gx_mmc.h` | 全文 1–94 |
| `work/wp12c/refs/meson_gx_mmc_uboot.c` | 全文 1–415 |
| `work/wp12c/refs/ShengUfs/AGENTS.md` | 全文 |
| `work/wp12c/refs/ShengUfs/RootLayout.h` | 全文 1–231 |
| `work/wp12c/refs/ShengUfs/RootWindowRead.h` | 全文 1–54 |
| `work/wp12c/refs/ShengUfs/TransferPoll.h` | 全文 1–28 |
| `work/wp12c/refs/ShengUfs/CompletionWait.h` | 全文 1–31 |
| `work/wp12c/refs/ShengUfs/RootCommands.h` | 470–549（hostRead4k）；其余未读 |
| `work/wp12c/refs/ShengUfs/VerifiedTableCache.h` | 1–40（头部说明）；其余未读 |
| `work/wp12c/refs/ShengUfs/NativeUfs.cpp` | 未通读；仅 grep 定位抽查 1589、1700–1710、1737、1879–1885、2079、2107 附近行 |

注意：NativeEmmc 的控制器是联发科 MSDC（`NativeEmmc.cpp:2-7`），与
Meson SD_EMMC 寄存器模型完全不同——它可对照的是**协议纪律与结构**
（命令选择、CMD12、完成判据、重试），不是寄存器位。

## 一、NativeEmmc 的读路径（问题 1）

**它根本不读 GPT。** 布局 = 在固定 LBA（kUserdataLba）直读 SHNGROOT
清单：`findEmmcLayout` 一次 `readBlocks(base, kUserdataLba, 8, block,
&failure)` 读 8 块（4096 B）解析清单（`NativeEmmc.cpp:724`）。没有
GPT 头/条目读取可供对照——GPT 读法只能对照 ShengUfs（见三）。

其 `readBlocks`（PIO 版 `NativeEmmc.cpp:292-438`，DMA 版 569 起同构）：

- **命令选择**：`blocks == 1? 17: 18`（`:319`、`:605`），块数写
独立寄存器 SDC_BLK_NUM（`:317`、`:602`），命令字带 SINGLE_BLK /
MULTIPLE_BLK 标志。
- **CMD12**：多块读**成功后必发**——PIO 版在 `:435-437`
`if (blocks > 1 &&!stopTransfer(base))` 判失败；
`stopTransfer`（`:270-290`）等控制器不忙、清状态、发 CMD12
（带 STOP_CMD 标志 `:282`）、清 FIFO、再等不忙。每个错误路径
（命令超时/错误/R1 错误/数据错误/未完成）对多块读也都调
stopTransfer。
- **发命令前纪律**：INTEN=0、状态全清（写 0xffffffff，`:304`）、
清 FIFO 并自旋等清除位落下（`:305-308`）、`waitNotBusy` 等
SDC_STS BUSY=0（`:313-315`）。
- **完成判据（双段）**：命令相位等 MSDC_INT 的 CMDRDY 或错误位
（`waitCommand`，`:258-268`，上限 kMaxPolls=1,000,000，pollPause
先 yield 自旋后 IODelay）；随后校验 R1 响应错误掩码（`:342-349`）；
数据相位把 FIFO 排空后，**仍必须再等到 XFER_COMPL 位且无错误位**
才算完成（`:405-431`，注释原文：Require an explicit
transfer-complete indication … even after all expected bytes
have been drained）。DMA 版同样等 XFER_COMPL 且 DMA STS 位落下
（`:688-707`）。
- **DMA 缓存**：传输前 `flush_dcache64` + `dsb sy`，完成后同样
再做一遍（`:618-620`、`:716-719`）。
- **重试**：窗口读 `doAsyncReadWrite` 每块最多 4 次尝试，失败间隔
stopTransfer + resetController + 递增延时（`:1185-1210`）。其
总线宽度/DDR 升级自检用「同 LBA 读两次 memcmp 逐字比对」的办法
验证新配置读得对（`:520-540`、`:547-560`）。

## 二、ShengUfs 的布局读取（问题 3）

- GPT 头：`hostRead4k(0, 1, 1, gScratch)` 单读一个 4K 块
（`RootLayout.h:65`）；条目：一次 `hostRead4k(0, entriesLba,
blocks, …)`，blocks = ceil(count×128/4096)（128 条目时 4 块 =
16 KiB 一笔读完，`:104-110`），随后对 count×128 字节算 CRC。
即 ShengUfs 的条目读也是**一笔多块读**，与我们 CMD18 读 32 块
同形（只是其传输是 UFS READ(10)，CDB 传输长度 = 块数，
`RootCommands.h:508-509`）。
- 同一代码库另有一处 GPT 扫描（NativeUfs.cpp 的 store 几何探测）
逐个 4K 块读条目（`NativeUfs.cpp:1710` 附近，grep 抽查）——两种
粒度并存。
- **完成判据双见证**：`pollUfsTransfer` 要求 doorbell 位清零**且**
OCS（完成状态）≠ 初值 15 才判 Completed，注释明言「A zero
doorbell alone does not prove that this command was accepted」
（`TransferPoll.h:14-22`）；致命中断位组另行判 Fatal。
- **重试内建于传输层**：hostRead4k 内有 hostRetryable 重试环
（`RootCommands.h:514-517`）。
- **读后逐块校验**：窗口读在拷贝前对每个 4K 块做 verify（哈希表
校验，`RootWindowRead.h:33-41`；VerifiedTableCache.h 头部说明）。

## 三、差异表（问题 2：主线/U-Boot/NativeEmmc vs 我们 MesonMmc）

我们 = `src/MesonMmc-x96maxplus/MesonMmc.cpp`；主线 =
`work/wp12c/refs/meson-gx-mmc.c`；U-Boot = `meson_gx_mmc_uboot.c` +
`meson_gx_mmc.h`。

| # | 项目 | 参考 | 我们 | 影响面 |
|---|---|---|---|---|
| 1 | 多块读终止（CMD12） | NativeEmmc 成功/失败都发 CMD12（NativeEmmc.cpp:435-437、270-290）；主线由 MMC 核心在数据命令后链式发 mrq->stop（meson-gx-mmc.c:233-243、1067）；U-Boot host 文件内无 CMD12（核心层不在 refs 内，未读） | 只在**失败**路径发（MesonMmc.cpp:268-274、771-777），成功路径不发 | CMD18 成功后卡留在 data 状态，下一笔命令的卡侧状态未定义 |
| 2 | 块计数上限 | 主线 max_blk_count = CMD_CFG_LENGTH_MASK = **511**（meson-gx-mmc.c:1270）；U-Boot DM b_max = 511（meson_gx_mmc_uboot.c:343） | 窗口读分块上限 kDmaBlocks = **512**（MesonMmc.cpp:754-756），512 & 0x1ff = 0 → LENGTH 编成 0 | 窗口读 ≥512 块的分块编码错误（布局路径分块 128，:56、256-257，不受影响） |
| 3 | 单块 LENGTH 编码 | 主线寄存器模式：单块不开 BLOCK_MODE、LENGTH = 字节数 512（meson-gx-mmc.c:836-842）；U-Boot：恒 BLOCK_MODE、LENGTH = blocks（meson_gx_mmc_uboot.c:185-186） | 恒 BLOCK_MODE、LENGTH = blocks & 0x1ff（MesonMmc.cpp:175） | 与 U-Boot（本盒每启在用）一致，非首要嫌疑 |
| 4 | 完成判据 | 主线：中断，完成 = EOC(bit13) \| RESP_STATUS(bit14)，CRC 位组（bits 0–10）与超时位（11/12）分开判（meson-gx-mmc.c:985-1001）；NativeEmmc：数据排空后仍须 XFER_COMPL 显式位；ShengUfs：双见证 | 只轮询 EOC 单一位（MesonMmc.cpp:201-213），成功判据 = EOC + 无 RESP_TIMEOUT + ERR_MASK(0x1fff)==0（:219-227） | 单见证：EOC 无法区分数据好坏（见 #5 的实测矛盾） |
| 5 | STATUS 高位语义 | 主线：bit31=BUSY、bit30=DESC_BUSY、bits23:16=DATI（DAT 线电平）（meson-gx-mmc.c:84-90） | 代码只用低 16 位（MesonMmc.cpp:97-100） | 实测 0x1ff2000 按主线语义 = 低半 0x2000（仅 EOC、无错误）+ DATI=0xff（DAT 全高=空闲）+ bit24（主线未定义）——控制器报告「干净完成」而数据 CRC 错，矛盾不在完成位，在数据通路本身 |
| 6 | STATUS 清除 | 主线：发命令前不清；IRQ 里只回写实际升起的位（raw & mask）W1C 确认（meson-gx-mmc.c:967-977）；初始化写 IRQ_EN_MASK(0x3fff)（:1252）。U-Boot：发前不清、完成后写 STATUS_MASK 清（meson_gx_mmc_uboot.c:263-264）。NativeEmmc：发前全清 + 清 FIFO（NativeEmmc.cpp:303-310） | 发前写 0xffff 全清（MesonMmc.cpp:178），完成/失败后再清（:224、237） | 清的位宽 0xffff 比主线初始化的 0x3fff 多 bit14/15；与 U-Boot 的「完成后清」时序不同。与 NativeEmmc 的「发前清」同路但它同时清 FIFO（Meson 寄存器模式无 FIFO 可清） |
| 7 | 发命令前等停稳 | 主线：request 开头写 START=0（meson-gx-mmc.c:917-918）；错误后 wait_desc_stop 等 STATUS 的 BUSY\|DESC_BUSY 落下、最长 5 ms（:1022-1037）。NativeEmmc：waitNotBusy 后才发命令 | 写 START=0 后**不等**停稳即编程 CMD_CFG/ARG（MesonMmc.cpp:161-190）；从不查 DAT0/卡忙 | 上一笔（尤其未发 CMD12 的 CMD18）残留状态与新命令的竞态窗口未关 |
| 8 | 时钟相位 | 主线 clk_init 固定 CO=180、TX=0、RX=0（meson-gx-mmc.c:449-451），set_ios 不按速度改相位；重采样仅 UHS、LEGACY/HS/DDR52 关闭（:597-608）。U-Boot：SM1 用 CO_PHASE_**270**、其余 180，TX 恒 000（meson_gx_mmc_uboot.c:70-84） | 暖/冷路都不写 CLOCK（MesonMmc.cpp:366-374），继承快照 0x10000259：按 U-Boot 位布局解 = div 25、src=DIV2(1 GHz)→40 MHz、CO=**180**、TX=000、ALWAYS_ON | 继承值与主线 180 一致、与 U-Boot 给 SM1 的 270 不同；但本板 LOS/CoreELEC 工作内核用主线驱动即 180（E0074），相位是弱假设（见五） |
| 9 | 超时编码 | 主线按数据/命令超时算 ilog2(ms) 填 CMD_CFG_TIMEOUT（meson-gx-mmc.c:828、859） | 恒 TIMEOUT_4S（MesonMmc.cpp:162），与 U-Boot 相同（meson_gx_mmc_uboot.c:188） | 与故障形态（spin=0 立即「完成」）无关 |
| 10 | CMD_CFG_RESP_NUM(bit22) | 主线有响应时置位（meson-gx-mmc.c:709） | 不置（MesonMmc.cpp:162-172）；U-Boot 同样不置 | 与本盒在用的 U-Boot 一致，非嫌疑 |
| 11 | CFG_ERR_ABORT(bit27) | 主线 cfg_init 置位「错误即中止链」（meson-gx-mmc.c:1086） | initCard 不置（MesonMmc.cpp:296-303）；U-Boot set_ios 亦不置 | 同上 |
| 12 | 重试 | NativeEmmc 每块 ≤4 次 + 复位重试（NativeEmmc.cpp:1185-1210）；ShengUfs 传输层重试环（RootCommands.h:514-517） | readBlocks 与窗口读**零重试**，一次失败整单失败（MesonMmc.cpp:248-283、748-800） | 故障形态是间歇坏——无重试使单次坏读直接判死布局 |
| 13 | DMA 缓存维护 | NativeEmmc 显式 flush_dcache + dsb（前后各一遍）；U-Boot 读前 invalidate_dcache_range（meson_gx_mmc_uboot.c:203-208）；主线靠 dma_map_sg / 一致性缓冲 | 靠 IOMemoryDescriptor prepare/complete（MesonMmc.cpp:259-266），sendCommand 内无显式缓存操作 | XNU prepare(kIODirectionIn) 的缓存语义未在本组 refs 内取证——待核项，不能据此下结论 |
| 14 | 布局读的命令粒度 | ShengUfs 条目一笔多块读（RootLayout.h:104-110）；NativeEmmc 清单一笔 8 块（NativeEmmc.cpp:724） | 头 CMD17×1、条目 CMD18×32、清单 CMD18×8（MesonMmc.cpp:484-485、529） | 与参考同形；多块本身不是原罪，差异在终止/判据/重试 |

## 四、关键事实小结

1. 三个参考一致的纪律：**多块读必须有显式终止**（CMD12 或核心
stop）、**完成要有独立见证**、**失败可重试**。我们三条都缺或
只做一半（CMD12 只在失败时、完成只看 EOC、无重试）。
2. 但 CMD12 缺失**解释不了** b2 的故障：那一启暖路径第一笔命令
就是 CMD17 读 LBA1 且数据坏，此前本启没有任何 CMD18。所以
「间歇读坏」至少还有一个与命令序列无关的成因（数据通路/采样
层），CMD12 只是叠加项。
3. status=0x1ff2000 按主线位定义是干净完成（差异 #5）——EOC 这
个见证本身没有撒谎的迹象，坏的是数据；v1.5.2 的 settled 复读
（MesonMmc.cpp:210-217）只复读 STATUS、未复读数据，对这点无
判别力，判别要靠「同 LBA 重读比对」。
4. 512 块 LENGTH 编成 0 是确定的编码缺陷（差异 #2），与当前
GPT 故障无关（布局路径 ≤128 块），但窗口读上线前必须修。

## 五、对 v1.6 修法的建议

**结论级（有参考一致性证据）：**

- A. CMD18 成功后也发 CMD12 收尾（对齐 NativeEmmc 的
stopTransfer 与主线核心 stop 链），且发下一笔命令前等
DESC_BUSY/BUSY 落下或 DAT0 释放（对齐 wait_desc_stop /
waitNotBusy）。范围限定：它修的是「连续读污染」，不是首笔
读坏的根因。
- B. 窗口读分块上限 512 → 511（或在 sendCommand 入口对
blocks > 511 直接拒绝），修 LENGTH 截断缺陷。
- C. 布局读加有限重试（≤3 次）：每次重试前 START=0 + 状态
全清 + CMD12 收尾；GPT 头与条目分别重试。对「间歇坏」这是
参考一致（NativeEmmc 4 次、ShengUfs 传输层环）且最对症的
工程手段。

**假设级（标明待验证）：**

- D.GPT 条目改 CMD17 逐块读（32 笔单块）：实测形态
（LBA1 单块对、LBA2 多块错）与「多块通路更易坏」相容，逐块
化能把布局解析与多块通路解耦、坏块可定位到块号；属绕开而
非修复，若逐块读仍间歇坏，则证明坏与块数无关、应转查采样
层。判别价值高、代价低，建议与 C 同轮上机（C 的重试对每块
生效）。
- E.布局读加「同 LBA 重读逐字比对」诊断：两读不一致
即通路间歇坏的直接证据（NativeEmmc 升级自检用的正是这招）；
只做诊断打印，不改判据。
- F.继承时钟 CO 相位 180 vs SM1 推荐 270：
本板工作内核（主线驱动、CO=180）能稳定读同一张卡（E0074、
E0082 中 Android 读卡正常），180 在本板有正面证据；除非
A–E 都做完仍坏，不动相位。
- G.XNU 的 IOMemoryDescriptor prepare(kIODirectionIn)
在本平台是否做足缓存失效：需查 XNU/IOKit 侧资料或用
flush/invalidate 显式化对照实验，不在本组 refs 的证据范围。

## 参考资料

- 本笔记全部行号引自上表所列文件；故障形态引 E0078/E0082、
F0062/F0063；本板工作内核用主线 meson-gx-mmc 引 E0074。
- 未读：U-Boot MMC 核心层（CMD12 是否由核心发）在 refs 之外；
meson-gx-mmc.c 中 SM1/G12A 的 of_match 在本文件版本里没有
（:1367 起只有 gx/gxbb/gxl/gxm/axg/t7），本板 LOS 内核的
绑定细节未核。
