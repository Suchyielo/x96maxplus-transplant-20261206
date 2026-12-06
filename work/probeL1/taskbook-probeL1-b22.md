# 探针 L1b-b22 任务书：本地生产卡图（原位换核）+ 看门狗诊断启动

> 前提：kernel22（MesonMmc v1.11.1 看门狗）已在 lingling 构建归档；b22 与 b21 的唯一功能差异是内核本身（kernel22 与 kernel21 同尺寸 51,163,136 B、启动参数逐字相同）。故卡图在 lingling 本地生产：以 card-b21-head.img 为底，用 Muse 的脚本 make_b22_head.py 做三层嵌套原位替换（head → UXBOOT.IMG → payload → kernel.macho），并重算 Android boot 图的头部 SHA-1 id。脚本已在 Muse 侧用同一对输入实跑验证：六个载荷文件提取哈希全对、独立 FAT 库（pyfatfs）复核一致、与 b21 底图的差异字节全部落在内核数据 + 20 B 头 id 内。**注意：载荷内 unixnu.toml 标题仍是 b21 字样（纯标识，不影响功能）；本轮身份以 kernel.macho 哈希为准。**

## 材料（均在 lingling 本地）
- `D:\caogao\wp9\card-b21-head.img`（134,217,728 B，sha256 `901145c6412cb493cfdb95e12294494d72edc92a4ad06330c85e3ecc8c9e3303`；若只有 .gz，解压后验此哈希）。
- `D:\caogao\wp9\kernel22-prelinked.macho`（51,163,136 B，sha256 `1e3ce766b3d742db6113548e4fb23c53168428c1f58944bd2139ee44d7fe8aa3`）。
- `D:\caogao\wp9\make_b22_head.py`（Muse 聊天附件交付，纯标准库 Python）。

## 第一段：生产（硬停段，门不过不许进第二段）
在 wp9 目录运行：
```
python3 make_b22_head.py card-b21-head.img kernel22-prelinked.macho card-b22-head.img
```
- 期望：退出码 0；六行提取校验全 `OK`（kernel.macho = `1e3ce766…`，其余五件 = b21 钉值，脚本内置）。
- 产物断言：`card-b22-head.img` sha256 = **`cdb46d68b24d3ebc5aefcc460621d068a3b92904036453409eda93e8e1e43fd3`**（与 Muse 本地同脚本同输入的产出逐字一致）；脚本打印的 uxboot sha256 = `8e8a26329d6b2fc877b769685a2bf4c52057810bcfb760cdc1ab9aa2c7908186`。任一不符即停、回报实测，不要改脚本硬凑。

## 第二段：写卡
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`。
- **只写 card-b22-head.img 前 126,877,696 B（LBA 0..247807）**，尾部不写。
- 读回断言：备 GPT myLBA = 61081599；p1 内 UXBOOT.IMG sha256 = `8e8a26329d6b2fc877b769685a2bf4c52057810bcfb760cdc1ab9aa2c7908186`；写后 userdata 首 1 MiB 哈希不变。

## 第三段：启动与采集
- 参数（以日志 DARWINBOOT command line 为准）：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1 -apfs_shared_datavolume`。
- 串口 COM5 被动采集（零发送），上限 900 秒；最后一条日志后静默 300 秒即停。不做回滚采集；结束拔卡。

## 判读（分段照实）
1. 三段复现：loader 无 refused；NRB packed=1、bytes=0x1180C0、capacity=4194304；Data mount-complete；hello, launchd；keybag 旁路复现（bootarg = 1、DONE MKB_INIT、FATAL=0）。
2. **看门狗在位**：bulk 阶段开始后应出现 `MMC-DIAG: wd reads=...` 行，约每 5 秒一行；照实报告总行数与首行原文。
3. 全序：期望跑到 tzinit 与 `Cache sent to launchd successfully`（b20 基线 bulk 48128）。
4. **若再停顿（本轮核心）**：把**最后 3 行 wd 原文**照录，并按 stage 解读报回——stage 编号：0=Idle 1=LockWait 2=Prepare 3=Send 4=Cmd12 5=WriteBytes。报哪侧窗口（w0=OS / w1=SystemOS）的 stage 与 age_ms 在涨、done_age_ms 是否在涨、wd 行本身是否还在出。

## 归档与报告
- 归档 `probeL1b22.log`、`probeL1b22-meta.txt`、`l1b22-write-result.txt`、`b22-produce-result.txt`（生产段的脚本输出与哈希）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
