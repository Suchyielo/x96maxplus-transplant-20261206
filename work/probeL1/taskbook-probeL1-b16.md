# 探针 L1b-b16 任务书：DATA_MOUNT 验证（kernel21 + 真种子）

> 前提：第二十六轮（含续轮）构建完成、kernel21 已归档。本轮变量：DATA_MOUNT 旗标 + 载荷 data.img 由占位 stub 换成 WP12c-4 真种子（`data-seed-21H461.dbr`，Data 卷 UUID 64C39613-5089-4773-814D-D29709CA3200）；卡布局、启动参数、userdata 不变。

## 材料
- `D:\caogao\wp9\card-b16-head.img.gz`：sha256 `ff317fa7cd27345db5ec2ed8f2e14eeb64e3d667d1f096629de4e57226755267`；解压 `card-b16-head.img` 134,217,728 B，sha256 `cd5e1bc2dac8998ee6cf0cd008d015268d97ad8117a3f7561b96941773123035`（GPT 与 b11–b15 相同，p1 内为 kernel21 载荷）。

## 卡与写前门
- 目标盘按序列号 `121220160204` 认 Disk 2，实测总块数 = **61,081,600**，不符即停。
- 写前只验 userdata **首 1 MiB** sha256 = `2db8ba1a9f037a473ff997275bcaef19233945309cdc1ae1b618e964387bffe7`。

## 写入（按 E0101 裁定）
- **只写 head.img 前 126,877,696 B（LBA 0..247807，GPT + p1）**，尾部 7 MiB 不写。
- 读回断言：主 GPT p1/p2/lastUsable 同前；备 GPT myLBA = 61081599；p1 uxboot.img sha256 `1999745a0e7f7355bbe348431de1d96cd13c93ce4233ae0635635f9de168ef10`；**写后 userdata 首 1 MiB 哈希不变**。

## 启动与采集
- 参数同 b15：`-v serial=3 debug=0x14e meson-mmc=3 meson-mmc-root=1`。
- 串口 COM5 被动采集（零发送），上限 600 秒；最后一条日志后静默 120 秒即停。唯一例外同前（U-Boot 回落 eMMC 时断电重上一次）。
- 不做回滚采集；结束拔卡。

## 判读（分段照实）
1. 回归：两窗 FNV、发布序、BSD root disk3s1、root authorized -> 1、rootvp = 0；bulk 汇总行在位。
2. 阶段 2 + carrier + 清单复现：disk4s1 mount-complete；shared_region 卷归属错误 = 0；两条 manifest sha384 见证 -> 1；`failed to get boot manifest hash` = 0；mount-phase-1/2 连续运行。
3. **DATA_MOUNT 判据**：无 `offline scratch Data mount failed` panic（data_prepare 失败会在 launchd 装载前 panic）。其成功本身无打印， verdict 看下游：
   - fixup-mobile-tmp 不再报 Read-only file system（/private/var 可写）；
   - keybag 任务不再 FATAL：无 `FATAL KEYBAG ERROR`、无 `REBOOTING INTO RECOVERY MODE`；
   - persona.kb 等 /private/var 写入不再失败。
4. fstab 与 BindFS 两行照实计数（预判仍出现且非致命，不算判据失败）。
5. 推进量照实记录（越过 keybag 之后跑到哪些任务/服务、最终停点原文）。

## 归档与报告
- 归档 `probeL1b16.log`、`probeL1b16-meta.txt`、`l1b16-write-result.txt`（含各自 sha256/md5）。
- 报告追加到 `probeL1-说明.txt`（保留前缀链，报告新总长与新 sha256）。
- 结束状态：断电、拔卡。
