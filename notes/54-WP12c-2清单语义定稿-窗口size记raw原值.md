# notes/54 WP12c-2 清单语义定稿：窗口 size 记 raw 原值

> 改号记录（2026-12-02）：本文件创建时编号 notes/51，与先有的 L1a-k9 分析（notes/51）撞号；已改号为 notes/54，notes/49、notes/53 中的引用已同步更新。notes/51 今后单指 L1a-k9 分析。

> 用途：销账 notes/49 待办 2（窗口 size 字段记 raw 还是对齐值），
> 给 WP12c-2 镜像制作器一张可直接照抄的清单表。依据：上游
> userdata.py（生产制作器）、ShengUfs RootLayout.h（共享解析器）、
> 我方 MesonMmc.cpp（已按 512 B LBA 改写）、iPadOS 17.7.11
> profile.toml。尺寸输入 E0068；本篇不新取数，只定语义。
> 2026-12-01 晚，L1a-k8 回报 data abort、第十四轮（kernel9）已发
> 出后由 Muse 本地读码定稿；与 L1/kernel9 的结果无关，
> WP12c-2 开工条件不变（待 L1 驱动真机验证通过）。

## 结论（先行）

- **size 字段 = 窗口磁盘镜像的 raw 字节数**（OS 6,077,580,800 B，
  SystemOS 3,303,014,400 B），不是 1 MiB 对齐值。
- **offset 字段 = 1 MiB 对齐的起始偏移**：OS 在 0x100000，
  SystemOS 在 OS 的 1 MiB 对齐尾之后（0x16A600000）。
- **image_bytes = 最终 cursor**（本轮 9,382,658,048 B），即
  1 MiB 对齐后的镜像总长；窗口条目的 sha256 只覆盖 raw 的
  size 个字节（不对齐填充部分不计入）。
- 物理顺序是 OS 在前、SystemOS 在后（profile 窗口顺序）；
  发布顺序与此无关，驱动侧 SystemOS 先、OS 后（notes/46 §7）。

## 证据链（四处原文一致）

1. **生产制作器 `~/workspace/tvbox/src/UniXNU/scripts/unixnu/userdata.py`**：
   `size = image_size(dmg)`（raw 盘尺寸）直接写入清单条目；
   `cursor += (size + MIB - 1) // MIB * MIB`（下一窗口 1 MiB 对齐）；
   `total = cursor` 后 `struct.pack_into('<IIQ', header, 8, …, total)`
   记 image_bytes；写入与摘要都只对 `size` 个字节
   （`disk_blocks(dmg, size)`、`done != size` 即报错、
   `digest` 只含这 size 字节）；`target.truncate(total)`，
   窗口之间的对齐空隙与尾部留零。
2. **共享解析器 `work/wp12c/refs/ShengUfs/RootLayout.h`**（findRootLayout）：
   窗口须 `size & 511 == 0`（512 对齐即可，不要求 4096 对齐），
   offset 须 4096 对齐且 ≥4096；另要求
   `((size + 4095) & ~4095) <= imageBytes - offset`（4096 垫后
   仍须落入镜像内）；重叠判定按 4096 垫后范围。raw 值满足全部
   条件（见下表验算）；若 size 记对齐值，条目摘要的语义与
   制作器原文冲突，且发布出的 media 会比真实 APFS 容器大
   1,014,272 B。
3. **我方驱动 `src/MesonMmc-x96maxplus/MesonMmc.cpp`**：
   同款边界检查（519 行 imageBytes 须 4096 对齐；
   524–525 行 `(size & 511)`、offset 4096 对齐、
   `size > imageBytes - offset`；550–551 行 4096 垫后重叠检查）；
   921–922 行 `device->configure(name, lba, layout->window[index].size)`——
   发布出的窗口 media 尺寸就是 size 字段原值，所以 size 必须
   是 APFS 容器的真实字节数。另注一处与上游的差异（不影响本轮）：
   我方检查缺上游 `((size + 4095) & ~4095) > imageBytes - offset`
   这一子句——尾窗口 4096 垫后超 image_bytes 时我方会放行而
   上游拒绝；本轮两窗口均不触此边界。
4. **OS 画像 `profiles/os/ipados-17.7.11-21H461/profile.toml:106–108`**：
   `[userdata] windows = [{name="OS", component="OS"},
   {name="SystemOS", component="Cryptex1,SystemOS", optional=true}]`——
   窗口顺序即物理顺序，OS 在前；同文件 `[root] os_volume_uuid`
   = `04769D26-2CA0-4825-B443-E2E5F88300F2`，与 E0068 实测的
   OS 卷 UUID 逐字节同（第三处互证：补丁常量、APSB 直读、
   profile 原文）。

## WP12c-2 清单表（定数，照抄）

| 窗口 | offset（字节 / 十六进制） | size（字节，raw） | sha256 |
|---|---|---|---|
| OS | 1,048,576 / 0x100000 | 6,077,580,800 / 0x16A408600 | 制作时对解码 raw 算（lingling 侧） |
| SystemOS | 6,079,643,648 / 0x16A600000 | 3,303,014,400 / 0xC4E00000 | 制作时对裸容器文件算（lingling 侧） |

- 清单头 1 MiB（0x0–0xFFFFF），SHNGROOT + 版本 1（无对象时；
  有对象才升版本 2）+ count 2 + image_bytes。
- **image_bytes = 9,382,658,048 B / 0x22F400000**（= SystemOS
  末端，恰为 1 MiB 整倍）。
- OS 窗口 raw 末端 6,078,629,376（0x16A508600），4096 垫后末端
  6,078,631,936（0x16A509000）；至 SystemOS 起始的空隙
  1,011,712 B 为零填充（制作器 truncate 留零，不写入、不计摘要）。
- SystemOS 末端 = image_bytes，无尾部填充。

## 解析器验算（raw 方案全过）

- OS：size % 512 = 0；offset % 4096 = 0；size ≤ image_bytes − offset
  （6,077,580,800 ≤ 9,381,609,472）；4096 垫后 6,077,583,360
  ≤ 同值。
- SystemOS：size % 512 = 0 且 % 4096 = 0、% 1 MiB = 0；
  offset + size = image_bytes（恰好顶满）。
- 重叠：OS 垫后范围 [0x100000, 0x16A509000) 与 SystemOS
  [0x16A600000, 0x22F400000) 无交集。
- image_bytes % 4096 = 0，且 ≤ userdata 分区字节数
  （分区容量待 WP12c-2 写卡时由 agent 按卡 GPT 实报；
  需求总量 9,382,658,048 B，卡 29.13 GB，E0067/E0068 已核装得下）。

## 附带更正（notes/49）

- notes/49「已量到的数」一节余数原记 1,514,752 B 系算术错误，
  已原处更正为 **1,014,272 B**
  （6,078,595,072 − 6,077,580,800）；对齐值 6,078,595,072 与
  总量 9,382,658,048 不变。
- notes/49 待办 2 已销账（见上）；待办 4（D 盘空间未核）仍在，
  WP12c-2 开工时由 agent 先报。

## 还未核（留给 WP12c-2 制作时）

- 两窗口的 sha256（须对 lingling 侧解出的 raw 算，本地无 raw，
  不可手填）；image_sha256 与清单头 SHA-256（头字节 0..4063）
  由制作器产出并写入报告。
- 上游 `unixnu userdata` 步在 lingling WSL 的实际落盘路径与
  命令行（profile 名、输出位置），按 WP12c-2 任务书定。
