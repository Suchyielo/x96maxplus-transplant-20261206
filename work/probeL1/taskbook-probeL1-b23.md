# 探针 L1b-b23 任务书：本地生产（kernel23）+ 写卡 + 看门狗三判启动

> 前提：R28 构建段完成，kernel23 已归档（51,163,136 B / `df379cd932f040459a7717375543a03f7a4031137c32c5003d62a0e75c497d8a`，Muse 已下载原件验哈希一致）。本轮与 b22 同法：以 b21 头图为底原位换核。启动参数与 b21/b22 完全相同（含 `-apfs_shared_datavolume`）；payload TOML 标题仍为 b21 字样（纯标识，轮次身份以 kernel.macho 哈希为准）。

## 材料
- `D:\caogao\wp9\make_b23_head.py`（聊天附件）：纯标准库嵌套原位换核脚本，与 b22 版仅差 kernel 钉值与标题。
- `D:\caogao\wp9\card-b21-head.img`（b22 段已用，134,217,728 B）；`D:\caogao\wp9\kernel23-prelinked.macho`（R28 归档件）。

## 第一段：生产（PowerShell 7 或任意 shell，D:\caogao\wp9）
1. 前置验：`card-b21-head.img` 与 `kernel23-prelinked.macho` 的 sha256 分别 = `901145c6…e330`、`df379cd9…7d8a`，不符即停。
2. 运行：`python make_b23_head.py card-b21-head.img kernel23-prelinked.macho card-b23-head.img`（WSL 或 Windows Python 均可；脚本退出码须 0，六行 `OK` 齐全：toml `db3e90e8…`、DarwinBoot.efi `d8475353…`、adt `5a5ed590…`、trustcache `7416ca4f…`、data.img `8b88ad37…`、kernel.macho `df379cd9…`）。
3. 产物断言：`card-b23-head.img` = 134,217,728 B，sha256 = `364bb174ed12ba2028fb5d9f9769fd7a5ce1dd7b1b878ef3181f754d77a60ad6`；脚本末行 uxboot sha256 = `4c72d8cc10e55e0919c51a5b63eb6a8a86299e9d2f53882cb110f7c368af061b`。任一不符即停，不改脚本。

## 第二段：写卡
- 对象 TF 卡（Disk 2，序列号 `121220160204`，总块数 61,081,600），序列号/块数不符即停。
- 写前断言：备份 GPT myLBA = 61081599；userdata 首 1 MiB sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`。
- 写入：`card-b23-head.img` **只写前 126,877,696 B**（LBA 0..247807），写后回读断言：p1 内 UXBOOT.IMG sha256 = `4c72d8cc…061b`；userdata 首 1 MiB 复验不变。

## 第三段：启动（COM5 被动采集，上限 900 秒 / 静默 300 秒收尾）
盒子断电，插卡上电，全程被动记录，不发任何串口输入。判读（逐项照录）：
1. 三段复现：无 `boot refused`；NRB `packed=1`、`bytes=0x1180C0`、`capacity=4194304`；Data mount-complete；`hello, launchd`。
2. keybag 旁路复现：`bootarg = 1`、`No system keybag loaded`、`DONE MKB_INIT` 各 1；`FATAL`=0。
3. **看门狗三判（本轮核心）**：
   - `MMC-DIAG: wd thread entered` 是否出现；
   - `MMC-DIAG: wd gate closed` 是否出现，及其 `bulk=`/`base=` 实值照录；
   - `MMC-DIAG: wd reads=` 总行数；照录首行与最后 3 行原文。
4. 全序：fsck、mount-phase-1/2、fixup、`DONE UMD_INIT`、tzinit、`Cache sent to launchd successfully`、`Early boot complete` 逐项有无与行号。
5. 若再停顿：照录最后 3 行 bulk 汇总（行尾含 `w0s=/w1s=` stage 码）与最后 3 行 wd（若有）；最终 bulk 值照实。
6. 异常计数：`device is not ready`、`Read-only file system`、`panic` 各计数。
7. 结束：**断电、拔卡**。

## 报告
归档 `probeL1b23.log`、`probeL1b23-meta.txt`、`l1b23-write-result.txt`、`b23-produce-result.txt` 至 `D:\caogao\wp9\`，报告追加至 `probeL1-说明.txt`（保留 211,450 B / `c2b208a4…` 前缀链），判读结果发回本聊天。
