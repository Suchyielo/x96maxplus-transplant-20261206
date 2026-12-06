# notes/41 — UniXNU 网页与本地文档复读（WP12b 相关）

日期：2026-12-01（老板指示，第八轮构建等待间隙）。承 notes/32
（网页与钉版差异）、40（K2 判读与插桩设计）。站点为较新修订，
与钉版源冲突时以钉版为准（既定原则）。

## 1. 读了什么

- 站点 /drivers/ram-block、/porting/bring-up（全文）；
- 本地 docs/porting/platform.md §3、docs/guide/userdata.md §3、
  docs/guide/debugging.md（启动参数表）；
- docs/.vitepress/device-records 中 RamBlock/root 相关条目
  （alioth、asteroids、amethyst、cupid、cmi）。

## 2. 结论（对 K3 计划的影响：无变更，一条假设增补）

1. **路径正当性再证**：alioth 记录原文——"The Data mount fails
   with ENOENT through /dev/md0 …; publishing the seed through
   RamBlock as a real IOMedia is the path that mounts."，且其
   状态行 "RamBlock IOKit device, not /dev/md0"。即：md0 失败、
   RamBlock-IOMedia 成功是生态实测路径，我们的 WP12b 方向无误，
   K2 的 md0 行与该记录的失败侧形态一致。附带：alioth 因 macOS
   27 API 原因把 RamBlock 钉在旧修订 4be2d7e——修订敏感性存在，
   但其约束（ml_static_mfree_prepare 等）与我们的 ipados-17.7.11
   钉版（00a6e5dd，目录 os_abi 正合）不相干，仅登记。
2. **同形先例（asteroids）**：其 T67/T72/T75f 出现过"root 挂载
   前静默挂死、无 IOMedia、CPU 全闲"，定案为锁序死锁——板级
   probe 在 preModLoad 拿类锁、与 bsd_autoconf 发布 IOBSD 后
   IOResources 配置线程加载 kext 的时序相撞；修复为
   zzyg-board-class-registration.patch（在 sKextLock 下注册）。
   **对我们的适用性已查**：我们的组件（ArmCpu/RamBlock 分叉、
   DarwinBoot）与 SoC/设备补丁中 grep 无 preModLoad 使用者，
   两仓库亦无 zzyg 补丁——该死锁的具体机制在我们的构建里
   没有对应物，假设保留为低先验。判别法与 notes/40 一致：
   若 K3 连 NRB-DIAG 入口行都没有，下一手就是线程等待状态
   取证（asteroids 的 T73 做法），而非再猜。
3. **根卷流程**：bring-up Stage 6 与 userdata.md §3 确认生态
   正道是 root_match_volume_uuid → /chosen/root-matching →
   驱动发布分区、方案发布卷、XNU 按 UUID 选 media——与
   notes/35 契约链一致；我们不设该 UUID 时走通用 HFS 等待
   （J/K2 所见），无矛盾。
4. **无隐藏前置条件**：platform.md 对 RamBlock 的板级要求只有
   "dense/packed 格式与 ADT 占位符相符"（已满足）+ 持久化回调
   （我们的 stub 模式不需要）。全部文档中未见 RamBlock 实例化
   还需额外启动参数、ADT 节点或注册步骤。
5. **调试参数**：debugging.md 的标准组合就是 `-v serial=3
   debug=0x14e`（我们现用）；未规定额外的 IOKit 匹配调试参数，
   K3 保持单变量（仅换插桩内核），不叠加启动参数以免改变时序。

## 3. 待办影响

- 探针 K3 判读表增补一行：无 NRB-DIAG 入口行时，候选解释按
  先验排序为 (a) metaclass/目录注册未生效（notes/36 挂账）、
  (b) 实例化窗口死锁（本注 §2.2，低先验）——两者都指向"查
  线程/目录状态"而非改 start() 逻辑。
