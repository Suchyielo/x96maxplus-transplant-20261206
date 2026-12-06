# notes/69 — 启动链消费者预描（第一遍）：fstab 地图与 b15 之后的预判

日期：2026-12-03。缘起：老板质询「最近的阻碍怎么不能提前
预知」后立项——把启动链逐环的入口条件在本地先描清，不再
一启撞一道。本稿是 host 只读分析，无新 E/F 编号（结论待
b15+ 真机证据落地时再登记）。

## 1. 方法与材料

- 原配 ADT：`work/ipsw/extract/DeviceTree.j120ap.im4p` 解出的
  `j120ap.adt`（249 节点）与我方 `work/b11/kernel.macho.adt`
  （18 节点）用自写 ADT 解析器（m1n1 格式：u32 属性数/子
  节点数 + 32 B 名 + u32 尺寸）全量对照。
- OS 卷镜像 `work/wp12c/os-uuid/os.raw` 与 SystemOS
  `work/ipsw/sysos.dmg` 做原始字符串挖掘（结果见 §4）。

## 2. 发现一：/filesystems/fstab 我方 ADT 完全没有（实锤）

原配 ADT 有完整的 `/device-tree/filesystems/fstab` 子树，
6 个条目（role 为二进制 u32）：

| 条目 | role | 挂载点 | order | pass | 备注 |
|---|---|---|---|---|---|
| system-vol | 0x01 | / | 0 | 1 | ro |
| preboot-vol | 0x10 | /private/preboot | 1 | 1 | ro |
| xart-vol | （空） | /private/xarts | 2 | 1 | xART 票据卷 |
| data-vol | 0x40 | /private/var | 3 | **2** | rw |
| update-vol | — | /private/var/MobileSoftwareUpdate | 5 | 2 | 嵌套 |
| hardware-vol | 0x140 | /private/var/hardware | 6 | 2 | 嵌套 |

- b14 的 `DT_get_fstab_entries: failed … /filesystems/fstab`
  即此缺口；mount-phase-1 当时容忍并续行到清单检查（pass 1
  的 preboot 槽已由 owner 缓存挂载以另一机制顶替）。
- **预判**：pass 2（mount-phase-2）就是 data-vol 一族——
  DATA_MOUNT 的 /private/var 挂载正是这张表要的东西。
  phase-2 会先卡 fstab 缺失还是先卡 Data 卷缺失，未核，
  b15/b16 的日志会回答；但问题已命名、有图，不再是意外。
- 是否需要给 ADT 补 /filesystems/fstab 子树：待 b15 证据。
  若 owner 路径全程顶替标准路径，可能永远不需要；若
  phase-2 按表索骥，则按原配 6 条目原样移植（值都在上表，
  fs_file/fs_name 已核，mntopts 原文在解析输出里）。

## 3. 发现二：/chosen 对照与 R25 的位置

- 原配 /chosen 含 iBoot 写入的 boot-manifest-hash——清单
  补丁 status 3（不覆盖已有身份）的防撞对象就是它；我方
  /chosen 无此属性（notes/66 §4 已核），R25 发布畅通。
- 我方 /chosen 其余差异（dram-base/size、text-fixups 等）
  是 DarwinBoot 链的既定形态，与 mount 链无关，不动。

## 4. 字符串挖掘：阴性结果（如实记）

- 在 os.raw（6.08 GB）与 sysos.dmg（3.30 GB）中以原始字节
  搜 `mount-phase-*`、`Bootstrapper`、`boot-manifest-hash`
  均为 **0 命中**——系统文件在 APFS 内是逐文件压缩存放的
  （推断：decmpfs/LZVN 一类，未核具体机制），明文挖掘此路
  不通。boot task 全表改走「fstab 地图 + 逐启日志延长
  观察序」获得，不为此建全量 APFS 解压器（成本不合）。

## 5. b15 之后停点预判表（置信度标注）

| # | 预判停点 | 依据 | 置信 |
|---|---|---|---|
| 1 | mount-phase-1 通过（清单发布后） | b14 致命因仅清单一项；fstab 行已证可容忍 | 高 |
| 2 | mount-phase-2 索要 Data（/private/var）或 fstab | §2 的 pass 2 表 + b14 的 data volume missing 行（phase-1 时"not required"，phase-2 是它的主场） | 高 |
| 3 | xART 卷缺失被索要 | fstab pass 1 有 xart-vol，我方无此卷；phase-1 未因此停（已过该 order 位置），大概率 env 不要求 | 中 |
| 4 | Data 挂载后：Update/Hardware 嵌套卷缺失 | 同为种子 Data 卷内的 APFS 子卷问题——种子制作时容器里只有 Data 一卷，mount 若按 fstab 逐项索要会缺；owner data_prepare 只挂 /private/var 本身，嵌套项多半由后续服务按需处理 | 中低 |
| 5 | shared_region check_np 两条（b11 起）后续发作 | 一直未定位，与缓存映射已分开（b14 未再现 map 失败）；列观察项 | 低 |

## 6. 参考资料

- work/ipsw/extract/j120ap.adt（原配全树解析，249 节点）；
  work/b11/kernel.macho.adt（我方 18 节点）。
- probeL1b14.log（940–989 行 boot task 序与 mount 报错）。
- notes/65 §3/§4、notes/68 §4（R25 判据与观察项）。
