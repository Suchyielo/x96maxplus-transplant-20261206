# 43 补读分析：根匹配契约与 HFS 缺根（2026-12-01，K4 已转发后补读）

> 缘起：老板指示补读此前未读文件/资料。对象：IOStorageFamily feed
> 余下链路（IOGUIDPartitionScheme::probe/start、IOPartitionScheme、
> IOMedia 的 Content 机制、IOBlockStorageDriver::acceptNewMedia/
> recordMediaParameters/mediaStateHasChanged 全文）、feed Info.plist
> 全部个性、原厂 slice 与 kernel5 的预链接个性对照、v1 插桩源码
> （round-8 包内 RamBlock 分叉）、xnu IOKitBSDInit 根匹配段、
> UniXNU 设备记录中 root_match_volume_uuid 的用法。
> 证据登记 E0063，结论 F0054。

## 1. 个性面排除（对照补完，此前未做成的一项）

kernel5 预链接信息中的 IOGUIDPartitionScheme 个性与原厂 slice
**语义逐项相同**：IOClass=IOGUIDPartitionScheme、
IOMatchCategory=IOStorage、IOProbeScore=0xfa0、
IOPropertyMatch{Whole=true}、IOProviderClass=IOMedia、
Content Mask=GUID_partition_scheme（slice 用 IDREF 压缩、
kernel5 展开写明，内容一致）。IOBlockStorageDriver 个性
（device-type=Generic ← IOBlockStorageDevice）亦同。
类字符串表计数两边全等（IOGUIDPartitionScheme ×4、
Content Mask ×4 等）。**"个性未入目录"假设正式排除。**

## 2. 链路纸面复核（补读后全通）

- IOPartitionScheme 无 probe 覆写：GUID scheme 的 probe =
  IOService 默认 probe → scan()；start() 发布分区 media。
- mediaStateHasChanged(online)：validateNewMedia（默认 true）→
  recordMediaParameters（仅 reportBlockSize/reportMaxValidBlock/
  reportWriteProtection 三查询，**不读块**；失败有 IOLog，
  K3 日志无此行）→ acceptNewMedia（失败有 IOLog，K3 亦无）→
  instantiateMediaObject(whole=true, hint="") → attach →
  registerService(async)。K3 的设备端调用序与此链自洽。
- v1 插桩语义复核（round-8 包内 v1 源码第 450 行）：
  doAsyncReadWrite 只记**首调**（static once）。故 K3 只证明
  "至少一次 LBA0 读已发出"，**不证明**扫描未走 LBA1/LBA2——
  此前收窄的故障域按此放宽；该 LBA0 读最可能来自某个分区
  方案的 probe（recordMediaParameters 不读块）。

## 3. 缺陷一：根匹配契约（GPT 桩盘永远等不到）

- IOKitBSDInit.cpp:855-868：无 rd=/boot-uuid 时 fallback 匹配
  {IOProviderClass=IOMedia, Content="Apple_HFS"}——K3/K2 日志
  里打印的 Waiting dict 即此 fallback，证明我方无根匹配配置。
- IOGUIDPartitionScheme::instantiateMediaObject：分区 media 的
  contentHint = **分区类型 GUID 的 uuid 文本**（uuid_unparse
  (ent_type)）；IOMedia::init 置 Content := hint；Content 仅在
  IOStorage 类别客户端以 Content Mask 附加时被替换。
- 全 feed grep `48465300` **零命中**——IOStorageFamily 内不存在
  GUID→"Apple_HFS" 转换表。故 GPT+HFS 桩盘即使扫描全通、分区
  media 正常发布，其 Content 也是 GUID 串，**永远匹配不上
  fallback 等待**。K3 的 Waiting 结局与"全链皆通、仅契约不合"
  完全自洽（与读失败/字节错误亦自洽，K4 继续分判）。
- 对照：IOFDiskPartitionScheme 个性自带 Content Table，
  "0xAF"→"Apple_HFS"；分区 media 的 hint 即 "Apple_HFS"，
  fallback 等待可解。生态正路是 [payload.adt]
  root_match_volume_uuid → /chosen 根匹配（IOUUIDMatching；
  设备记录 amethyst/cmi/dagu/dby-w09/e5/evb10 皆用此路），
  那是 WP12c（APFS 根）的机制，改动面大。

## 4. 缺陷二：HFS 根本不在预链接根内

- kernel5 二进制串检：`com.apple.filesystems.hfs`、
  `hfs_mount`、`hfs_vfs`、`HFS+` **全为 0**；原厂 slice 则
  hfs bundle id ×3、hfs_mount ×50——原厂预链接含 HFS。
- 我方 board.toml [kernel.prelink] roots（镜像 OS profile，
  30 个根）含 apfs 与 IOStorageFamily，**无 hfs**。即：即使
  根等待被满足，挂载也会因无 HFS VFS 驱动失败。
- 修复 = board.toml roots 加 `com.apple.filesystems.hfs`
  一行 + 重建（round 10）；kext 在 donor 内存在（原厂核含），
  预链接器能否按根拉入由 round 10 的串检门（hfs_mount>0）
  与构建结果判定。

## 5. 结论与行动（F0054）

WP12b 桩盘设计有两处契约缺陷（匹配、挂载），均与 RamBlock/
存储链无关。K4 照跑（FNV+全读序证明存储链本身，kernel5 无
hfs，其上限即链证明，不能过根等待——预期管理）。K5 预案
（本地已备）：桩盘 v3 = MBR 单分区 0xAF + 原 HFS+ 卷
（2,621,440 B，sha256 34f6360c…，独立解析通过）+ kernel6
（round 10：roots+hfs，RamBlock 保持 v2 插桩）→ 一启同时验
匹配与挂载。桩盘 HFS+ 卷的可挂载性本身**未核**（自制最小卷，
hfs.kext 可能拒挂——拒挂报错亦证明链已达文件系统层）。
