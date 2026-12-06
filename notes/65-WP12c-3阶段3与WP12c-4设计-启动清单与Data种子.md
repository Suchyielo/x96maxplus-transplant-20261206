# notes/65 WP12c-3 阶段 3 与 WP12c-4 设计：启动清单与 Data 种子

> 用途：WP12c-3 阶段 3（BOOT_MANIFEST + DATA_MOUNT）与 WP12c-4
> （Data 种子）的本地设计稿。b13 结果未出，本稿只做设计与
> 待办登记，不改构建、不改任务书、不动任何设备；执行时机
> 待 b13（见 §1）。2026-12-03 早 Muse 本地准备。
>
> 读物与覆盖范围见 §8；承重结论双源或原文逐字核对，单源处
> 明写；未核项集中列在 §7，不混进已核结论。

## 1. 现状与触发条件

- b13 已交付待跑：kernel18（MesonMmc v1.9，51,154,944 B，
  c4c9f374…c7c5）+ 头图 cb114e2b…a571，600 秒采集窗；写前
  /写后 userdata 断言已降级为首 1 MiB（PORTING-RECORD 续140）。
- b12 已证：SystemOS 缓存挂载成功、launchd 开始装载 dyld
  缓存分页读取；未达 ignition 是 bulk 读约 1.1 MB/s（notes/64）。
  b13 判的是 v1.9 吞吐修复后 launchd 能推多远。
- 执行触发（条件句，不预设结果）：
  - 若 b13 停在 Data 相关点（/private/var 挂载、Data 卷查找、
    或 ignition 之后的首个 Data 需求），WP12c-4 的需求即被
    真机证据钉死，按 §5/§6 排 macOS 会话；
  - 若 b13 已越过 ignition 且未见 Data 需求，阶段 3 的顺序
    重估，本稿 §4 的分轮建议作废重议；
  - 无论哪种，R24（BOOT_MANIFEST 单开）都不依赖 Data 种子，
    可在 b13 判读后立即开。

## 2. 阶段 3 旗标链（构建脚本原文）

依据：`scripts/build-xnu-4k-baseline.sh` 411–536 行（本地
UniXNU 副本逐字读；本地镜像 r21 同段已核对一致，见下）。

- `XNU_OWNER_BOOT_MANIFEST=1` 要求 `XNU_OWNER_CACHE_STARTUP=1`
  （已有，kernel17/18 在位）；否则构建脚本直接报错退出。
- `XNU_OWNER_DATA_MOUNT=1` 要求 `XNU_OWNER_BOOT_MANIFEST=1`；
  否则报错「Scratch Data requires authenticated original
  OS/owner metadata startup」。
- 头文件生成（脚本 437–475 行，内嵌 Python）：仅当
  DATA_MOUNT=1 且 NATIVE_RAM_BLOCK=1 时，才要求环境变量
  `XNU_OWNER_DATA_VOLUME_UUID`（须为合法 UUID，否则构建失败
  并提示）；CACHE/ROOT/APP 三个 UUID 由 board.toml [root]
  的 env 填入——其中 CACHE 的脚本默认值字面就是我方实测值
  `8846FE78-2910-4297-AF97-D59BB6F8FC16`，ROOT 取
  `[root] os_volume_uuid`（04769D26…，与 E0068 同值）。
  APP 卷我方画像未命名，留空不定义。
- 失效印戳自动处理：BOOT_MANIFEST 变化时删
  `IOKitBSDInit.cpo` + `kern_exec.o`；DATA_MOUNT 变化时删
  `kern_exec.o`（.owner-boot-manifest-mode /
  .owner-data-mount-mode）。任务书不用手写清理步骤。
- DEVELOPMENT 门：两补丁的 `#error` 门分别是
  `#if !DEVELOPMENT && !DEBUG`（manifest 补丁）与
  `#if !defined(XNU_OWNER_BOOT_MANIFEST) ||
  !XNU_OWNER_BOOT_MANIFEST`（data 补丁前置）。
  我方构建是 DEVELOPMENT（脚本 104/148 行
  `KERNEL_CONFIGS=DEVELOPMENT`），两门均过，不用另改配置。
- 基线守护扫描（防自证清单 E 区，2026-12-03 新扫）：
  本地镜像 `work/wp9-build/mirror/build-xnu-4k-baseline.r21.sh`
  425–536 行——BOOT_MANIFEST / DATA_MOUNT 只有上述验证链，
  没有 AUDIT/TRUST 那种“合格存储”额外守护（第二十一轮的
  拦停形态未重现）。未核：lingling  live 脚本若已从 r21
  演进，R24 任务书前置步须重扫 live 脚本同段，不默认沿用。

## 3. BOOT_MANIFEST 的行为（补丁全文 72 行）

依据：`patches/xnu/offline-owner-boot-manifest.patch` 全文逐字读。

- 位置：`native_owner_publish_boot_manifest()`，由
  `native_owner_cache_prepare()` 在无错误、cache 已认证、
  root 复核通过时调用（见 §3 末的调用条件）；不是独立的
  启动阶段。
- 内容：对 root 卷（role 1）与 cache 卷（role 2）各取
  `native_verified_block_manifest_sha384` 摘要，再以域串
  `VerifiedRoot.OwnerBootSet.v1` + 两角色 + 两摘要做
  SHA384，写入 /chosen 的 `boot-manifest-hash`，并打标签
  `owner-boot-manifest-domain`；随后用
  `IOGetBootManifestHash` 读回比对，一致才算成功。
- 状态码（`native_owner_boot_manifest_status` 全局）：
  0 成功；1 摘要失败或 root==cache；2 无 /chosen；
  3 /chosen 已有 `boot-manifest-hash` 或
  `owner-boot-manifest-domain`（不覆盖已有身份）；4 读回
  不一致。任一失败 → cache_prepare 返回 EAUTH →
  `panic("offline owner SystemOS mount failed: %d")`。
  即：清单失败不是静默降级，是在缓存挂载点直接 panic。
- 我方无需改补丁：补丁内 root UUID 字面就是
  `04769D26-2CA0-4825-B443-E2E5F88300F2`（与 E0068 实测、
  board.toml [root] 同值，同供体 IPSW）；cache UUID 取自
  cache_prepare 的入参 volume（SystemOS 卷）。
- 验收与判读（诚实记法，E0099 的教训）：
  - Host 门可用字符串：`owner-boot-manifest-domain`、
    `boot-manifest-hash`（补丁字面量）各 ≥1；另加
    `native_owner_boot_manifest_status` 符号存在（nm 查，
    不是 strings——它是全局变量名，strings 不可靠）。
  - 设备判读不对称：publish 成功时补丁内**没有任何打印**
    （无 IOLog），失败时才以 panic 响亮报错。所以 b14 的
    判据只能是：缓存挂载仍完成（mount-complete 照常）且无
    清单 panic；status==0 本身没有日志行可直接核对，不得
    在任务书里编造一条不存在的“manifest ok”判读行。
  - R24 前置检查（任务书条目）：确认我方 ADT 不含
    `boot-manifest-hash` / `owner-boot-manifest-domain`
    属性（notes/61 的 b11 ADT 只加了 root-matching 一处；
    R24 前用 plist 检查重核一次），否则 publish 必以
    status 3 失败。

## 4. DATA_MOUNT 的行为（补丁相关段逐字读）

依据：`patches/xnu/offline-owner-systemos-mount.patch`
约 183–289 行（`native_owner_data_prepare` 全文 +
`load_init_program` 内两处调用点）；该补丁其余部分
（cache_prepare）已在 notes/63 读过，本轮未重读全文，
见 §8。

- 调用点：`load_init_program` 内 cache_prepare 之后、
  launchd 装载之前；失败即
  `panic("offline scratch Data mount failed: %d")`——
  同样是 panic，不是降级。
- 我方走 RAM_BLOCK 分支（`XNU_NATIVE_RAM_BLOCK=1`）：
  分支逻辑：
  `native_ram_block_volume_seed(XNU_OWNER_DATA_VOLUME_UUID,
  …)` 按种子卷 UUID 取设备、基址与大小；门限：大小非零、
  ≤1 TiB、4096 对齐；随后以 `apfs` 把该设备挂到
  `/private/var`（可写，flags 0），再验实际设备 == 种子
  设备、非只读、fstypename 为 apfs；stage 0→4。
  该分支在位的前提是 `XNU_NATIVE_RAM_BLOCK=1`：defconfig v4
  已有 `CONFIG_XNU_NATIVE_RAM_BLOCK=y`（notes/36），且多轮
  kernel 的 strings 复验均含 `= NativeRamBlock 1`（kernel13、
  kernel16/17/18 的验收记录）。
  另一分支（`mdevlookup(0)` / md0 路径，大小 ≤2 GiB）
  是 RAM_BLOCK=0 的形态，不是我方路径，判读时勿引用。
- 种子卷 UUID 是**新身份**：make-data-seed 造卷时生成，
  与 OS（04769D26…）、SystemOS（8846FE78…）均不同；
  它是 R25 构建的环境变量输入（§2），须在种子造好后
  从 .dbr 实测回填，不得手编、不得沿用 gtaxllte 的
  `76BACD4A-80F1-48F0-B5B6-5A3DE1F123A5`（那是别人的安装身份）。
- 验收与判读：
  - Host 门：strings 含种子 UUID 字面（头文件 define
    编进 kern_exec.o）；`native_owner_data_status` /
    `native_owner_data_stage` 符号存在（nm 查）；字面量
    `offline scratch Data mount failed` ≥1。
  - 设备判读同样无专用打印行：prepare 内无 IOLog；
    判据是推进量——launchd 越过 b13 的停点，且后续出现
    /private/var 的真实写入证据（以当时的日志与行为为准，
    不预写具体行）。
  - Host 预验可用：`scripts/check-native-data-mount-path.py`
   （70 行，读过）对 kern_exec.c 抽出的
    `native_owner_data_prepare` 做 9 场景故障注入 host 检查
    （mock APFS/挂载，不跑真 APFS、不定硬件）；R25 前跑
    一次，9/9 通过才发构建——这是“验验证者”之外、验消费
    者本身的一道独立检查。

## 5. 分轮建议（单变量，待老板定）

- R24：只开 BOOT_MANIFEST → kernel19，b14 一启。判据：
  §3 的 host 门 + b14 缓存挂载照常完成、无清单 panic。
- R25：BOOT_MANIFEST 保持 + DATA_MOUNT 开 + 种子 .dbr
  进载荷 data.img 槽 → kernel20，b15 一启。判据：§4 的
  host 门 + launchd 越过 b13 停点。
- 这样分的理由：DATA_MOUNT 的 panic 会掩盖清单结果，
  两旗标同轮开则 b15 一旦 panic 分不清是谁的错；且种子
  尚未制作，R25 本来就排在 macOS 会话之后。尺寸按 E0095
  惯例记实测为新预期，硬顶 54,908,928 B 不变。
- defconfig 增量：R24 加
  `CONFIG_XNU_OWNER_BOOT_MANIFEST=y` 一行；R25 再加
  `CONFIG_XNU_OWNER_DATA_MOUNT=y`，并在构建环境给
  `XNU_OWNER_DATA_VOLUME_UUID=<种子实测 UUID>`。
  board.toml [root] 不动。UNION / CRYPTEX_FILES / AIR_INIT
  仍不开（notes/63 的划分不变）。

## 6. WP12c-4：Data 种子制作（macOS 会话，攒批）

依据：notes/62 预研 + 本轮重读的种子脚本全文。

### 6.1 工具选型（已定，可直接用）

- 用 `scripts/make-data-seed.py`（103 行，全文逐字读）：
  iPadOS 路径——32 MiB APFS Data 卷（hdiutil）→ 拷 OS 的
  `/private/var` 模板（跳过 staged_system_apps，保留符号
  链接与权限）→ 补 keybags/mobile/tmp/tmp/run 与
  containers 目录 → `packed_ramdisk.pack` 打包 →
  `seed-data-grow.py` 扩容 → 输出 data.dbr。种子是安装态，
  日后构建复用同一份，不得随手重造。
- 不用 `scripts/make-macos-data-seed.py`（398 行，只读了
  开头 docstring 与参数段）：那是 macOS 系统卷的 Data
  种子（firmlinks、--volume-uuid、建 macOS 用户），与
  iPadOS 无关；名字相近，别拿错。
- 备选（仅当 make-data-seed 失败）：gtaxllte 走过的老路——
  `prepare-owner-data-fixture.py`（69 行，全文读）造 32 MiB
  卷 → 手工 packed_ramdisk.pack → `seed-data-grow.py`
  扩容。注意 fixture 脚本钉死了 launchd sha256
  `8cec9a3c44a443b08e977ccc5d577850316ad428c575dc01f09b018dbd5b6a25`
  （要求“未改动的供体原版 OS 挂载”），用之前必须先核对我
  方 OS 的 launchd 哈希是否就是该值；make-data-seed 没有
  这道钉死检查（只验 launchd 存在 + private/var 是目录），
  这也是优先用它的理由之一。
- gtaxllte 对照（`docs/.vitepress/device-records/gtaxllte.toml`
  storage 段 106–107 行）：种子扩到 8 GiB，卷 UUID
  `76BACD4A-80F1-48F0-B5B6-5A3DE1F123A5`，打包后
  1,040,512 B；并记“Preboot 不需要——SystemOS 已是整盘
  SHNGROOT 窗”。我方同供体、同 UUID 体系，该对照可直接参照，
  但卷 UUID 与打包体积须以我方实测为准。

### 6.2 命令形态与输入

- `python3 scripts/make-data-seed.py <os_mount> <output.dbr>
  --gib N --build 21H461 [--skip-setup]`
- os_mount 来源（macOS 会话内）：把 IPSW 的 OS dmg
  （`044-76034-038.dmg`，本地 `work/wp12c/os-uuid/` 已有；
  lingling 上 IPSW 在 `D:\caogao\IPSW\`）用 hdiutil 只读挂载，
  取其 OS 卷；须含 `/sbin/launchd` 与 `private/var`。
- --gib 建议 8（照 gtaxllte），待核见 §7。--skip-setup
  见 §7 待老板定（脚本行为：写 purplebuddy SetupDone 等，
  跳过 Setup Assistant；不定默认值）。
- 种子 UUID 的读取：造好后从 .dbr 的 APFS 容器头取
  （NXSB 头 72:88 字节，seed-data-grow.py 同款做法），
  再用本地 APFS 工具（work/wp12c/os-uuid/scan_apfs.py
  一系）复核；同时记 packed 后的字节数与 sha256。
  产出归档：.dbr + 一份 seed 报告（UUID/大小/哈希/--gib/
  --skip-setup 取值）进 `D:\caogao\wp9\`，并给 Muse 一份
  Drive 链接做本地复验（同 kernel 回收的路子）。

### 6.3 macOS 会话的攒批清单（一次切换做完）

按 notes/62 §4 的纪律，macOS 会话只开一次、事情一次做完。
会话任务书（待 b13 触发后写正稿）至少含：

1. 会话前检查：黑苹果能进 macOS 桌面；hdiutil/diskutil
   在位；Python3 在位；UniXNU 脚本的来源——macOS 侧能否
   直接读到 `scripts/make-data-seed.py` 与
   `drivers/DarwinBoot/Test/packed_ramdisk`（待核，见 §7，
   若读不到须先拷一份过去，不得现找）。
2. OS dmg 只读挂载，核 launchd 存在；若走 fixture 备选，
   先核 launchd sha256 再动手。
3. 跑 make-data-seed（--gib 与 --skip-setup 按 §7 定稿值），
   不覆写已有的种子（脚本自带拒覆写门）。
4. 读 UUID、记报告、本地验 .dbr（NXSB 魔数、大小、UUID）。
5. .dbr 归档 `D:\caogao\wp9\`，Drive 链接发 Muse 复验。
6. 回 Windows/WSL 后：种子 UUID 进 R25 构建环境（§2），
   载荷 data.img 槽换 .dbr（ADT 的 RAMDisk 映射已在位，
   notes/62 §1），再组 b15 套件。

## 7. 未核 / 待老板定的事（集中在此，不混入结论）

1. b13 结果——本稿全部执行的触发条件，未出。
2. `--gib` 取值：建议 8（gtaxllte 同款）；待核——8 GiB
   逻辑卷在 4 GB 内存盒子上的 RAM 成本：packed .dbr 只含
   非零页，但须核 NativeRamBlock 是否稀疏呈现（不把逻辑
   全长物化进内存），R25 前读 NativeRamBlock 相关段或以
   gtaxllte 的平板内存为旁证；未核前不把 8 写死进任务书。
3. `--skip-setup` 开不开：老板定。开则跳过 Setup Assistant
   直达可用态；不开则保留首次开机流程作观察。两种都不
   影响种子本身的合法性，只影响首启看到什么。
4. R24/R25 分轮还是合轮：本稿建议分轮（§5 理由）；老板
   12-02 说“感觉有点慢”、稳妥单变量与激进捆绑尚未选定——
   若老板选捆绑，R24/R25 可并为一轮（清单+种子一次进），
   但须接受 panic 归因变难的代价，判读时先分后合。
5. macOS 侧的脚本来源路径（§6.3 第 1 条），会话前核。
6. lingling live 基线脚本若已超 r21，R24 前重扫同段（§2）。
7. ADT 不含 boot-manifest 属性，R24 前置复核（§3）。

## 8. 参考资料与覆盖范围

本轮逐字读过（结论所依）：

- `~/workspace/tvbox/src/UniXNU/patches/xnu/offline-owner-boot-manifest.patch`
  全文 72 行（§3 全部结论所依）。
- `~/workspace/tvbox/src/UniXNU/patches/xnu/offline-owner-systemos-mount.patch`
  约 183–289 行（data_prepare 全文 + 两处调用点，§4 所依）；
  该补丁其余段（cache_prepare）在 notes/63 已读，本轮未重读。
- `~/workspace/tvbox/src/UniXNU/scripts/build-xnu-4k-baseline.sh`
  411–536 行（旗标链、头文件生成、印戳，§2 所依）；另核
  104/148 行（DEVELOPMENT）、216–228 行与 733 行
  （RAM_BLOCK 门）。
- `~/workspace/tvbox/src/UniXNU/scripts/make-data-seed.py`
  全文 103 行；`seed-data-grow.py` 全文 196 行；
  `prepare-owner-data-fixture.py` 全文 69 行；
  `check-native-data-mount-path.py` 全文 70 行；
  `check-native-ram-data-checkpoints.py` 全文 69 行
  （§6 与 §4 末的 host 预验所依）。
- `~/workspace/tvbox/src/UniXNU/scripts/make-macos-data-seed.py`
  开头 docstring 与参数段约 60 行（仅用于区分 iPadOS/macOS
  两脚本；正文未读——不是我方路径）。
- `~/workspace/tvbox/src/UniXNU/docs/.vitepress/device-records/gtaxllte.toml`
  storage 段 89–114 行（种子 8 GiB / UUID / 打包体积对照，
  §6.1 所依）。
- 本项目：notes/59（阶段 1 旗标与 RAM_BLOCK 在位证据）、
  notes/60（b11/真根）、notes/62（WP12c-4 预研）、notes/63
  （阶段 2 设计与旗标划分）、notes/64（b12 判读与 v1.9）、
  PORTING-RECORD 续133–140；本地镜像
  `work/wp9-build/mirror/build-xnu-4k-baseline.r21.sh` 425–536 行
  （基线守护扫描，§2）。
- 未读：`patches/xnu-12377/` 下的同名补丁副本（与
  `patches/xnu/` 的差异未比对；我方构建走 `patches/xnu/`
  一系，见 notes/63，此差异不改变本稿结论，R24 前若构建
  脚本切了补丁目录须重核）；`make-macos-data-seed.py` 正文；
  NativeRamBlock 源码的稀疏呈现段（§7 第 2 条待核项）。

未产生新的证据/发现编号：本稿是设计准备，无新增真机或
host 实测证据；E/F 编号待 R24/R25/b14/b15 的证据落地时再登记。
