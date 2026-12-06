# R28 任务书：MesonMmc v1.11.2 构建 kernel23 + b23 本地生产并启动（一段式）

> 前提：b22 全序历轮最远（54 任务、Early boot complete），但看门狗零行——启动块已证执行、线程创建已证成功、源码复读无哑火点（notes/79）。v1.11.2 只加三件判别：线程入口打印、首圈门值打印、bulk 汇总行捎带 stage 码。传输与打点零改动。

## 材料
- `D:\caogao\wp9\MesonMmc-v1.11.2.cpp`：60,699 B，sha256 `a031cab59195b645334ea4886d29204fa022da42aa005e32c22a6fff68264f76`（聊天附件交付；落地先验哈希）。
- 生产脚本 `make_b23_head.py`：构建段完成后由 Muse 按 kernel23 实测哈希生成并另行交付（仍以 card-b21-head.img 为底原位换核）；本任务书先行至构建段，生产/启动段待脚本到齐后接续，不要自行改脚本凑数。

## 第一段：构建（WSL，root，~/unixnu-build）
1. 现场确认：`MesonMmc-x96maxplus/MesonMmc.cpp` 应为 v1.11.1（`790ead26…`），`.v110bak` 在位；不符即停。以 v1.11.2 覆盖，验哈希 = `a031cab5…`。
2. 构建：导出 `XNU_OWNER_DATA_VOLUME_UUID=64C39613-5089-4773-814D-D29709CA3200` 后 `./unixnu build kernel -D ../UniXNU-x96maxplus`（与 R27b 同路）；tree 同步哈希不一致即停。
3. 验收门：构建 rc=0；`owner-data-volume.h` 三行断言同前；`libMesonMmc.a` strings `MMC-DIAG` = **78**；未剥离内核含 `MMC-DIAG: wd reads=`、`wd thread entered`、`wd gate closed` 各 ≥1；kernel23 ≤ 54,908,928 B。
4. 归档：**kernel23**（macho + json）cmp IDENTICAL、kernel16–22 不动；产物放 `D:\caogao\wp9\`，回报大小与 sha256。

## 第二段：生产 + 写卡 + 启动（待 make_b23_head.py 到齐后接续）
- 生产：`python3 make_b23_head.py card-b21-head.img kernel23-prelinked.macho card-b23-head.img`，六行 OK 且产物哈希合书内钉值，不过即停。
- 写卡/采集：与 b22 书第二、三段完全相同（Disk 2 序列号、61,081,600 块、userdata 首 1 MiB 钉值、只写前 126,877,696 B、COM5 被动 900/300、结束拔卡）。
- 判读（在 b22 判读基础上加看门狗三判）：
  1. `MMC-DIAG: wd thread entered` 是否出现（出现=线程真跑过）。
  2. `wd gate closed` 是否出现及其 bulk/base 实值。
  3. `MMC-DIAG: wd reads=` 总行数；若再停顿，照录最后 3 行 wd 与最后 3 行 bulk 汇总（汇总行尾带 `w0s=/w1s=` stage 码）。
  4. 全序复现：keybag 旁路、54 任务量级、tzinit、Cache sent、Early boot complete 是否再现；终点 bulk 值照实。

## 报告
- 构建段追加 `wp9-说明.txt`；启动段归档 `probeL1b23.log`、`probeL1b23-meta.txt`、`l1b23-write-result.txt`、`b23-produce-result.txt`，报告追加 `probeL1-说明.txt`（均保留前缀链）。
