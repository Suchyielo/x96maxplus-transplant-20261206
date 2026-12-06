# 任务书 v2：macOS 会话——WP12c-4 Data 种子制作（lingling 黑苹果侧执行）

本文件自包含：在 macOS 的「终端」里从上往下执行即可，老板本人
或 macOS 侧的 agent 都能照做。每一步都写了预期现象与不过时的
处置。**全程只做种子这一件事**，与电视盒子、TF 卡无关。

## 0. 目标与产物（先看清再动手）

- 目标：用 UniXNU 官方脚本，从 iPadOS 17.7.11 的 OS 卷模板
  制作一份 APFS Data 卷种子 `data.dbr`，并读回它的卷 UUID。
- 种子是**安装状态**：UUID 与事务元数据在制作瞬间定型，
  后续所有构建（R26 起）与启动都用这一份。做成后永不重做；
  脚本本身也拒绝覆盖已有输出。
- 最终交付三样：`data.dbr` 本体、它的 sha256、Data 卷 UUID
  （原文照抄），外加一份会话报告（第 8 节清单）。
- 预计时长：顺利 30–60 分钟；若触发 Xcode 命令行工具安装，
  另加 10–30 分钟（见 2.3 的分支，由老板决定是否当场装）。

## 1. 切 macOS 之前（Windows 侧，老板亲自做）

1. 盒子与卡不用管（b15 的卡应已拔出；没拔也无妨，本会话
   不碰盒子）。
2. Windows 侧没有要保存的工作即可重启；在 OpenCore 引导
   菜单里选 macOS 进入桌面。
3. 材料已在 D 盘就位（Muse 已核）：
   - `D:\caogao\IPSW\iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw`
     （6,835,124,840 B，文件名与大小已钉死，就是这个）；
   - `D:\caogao\wp9\data-seed-tools.zip`
     sha256 `d98c6291335342be57434f2ad5e09643f712aa4d5c8f6ae01bdb100cae6fbf13`。

## 2. macOS 环境检查（终端逐条跑，任一不过先停下报告）

打开「终端」（Terminal），以下命令逐条执行并留存输出。

### 2.1 系统与磁盘空间

```
sw_vers
df -h ~
```

- 记录 macOS 版本（写进报告）。
- 家目录所在卷可用空间应 ≥ 20 GB（IPSW 解压约 7 GB + 挂载
  与临时文件）。不足则先清理或换工作卷，报告后再继续。

### 2.2 基础工具

```
hdiutil info | head -3
diskutil --version 2>/dev/null || diskutil list | head -5
```

- hdiutil、diskutil 是系统自带，能出输出即可。

### 2.3 python3 与命令行工具（最可能的绊脚点）

```
xcode-select -p
python3 --version
```

- 两条都有正常输出（路径 + 版本号）→ 过。
- 若 `python3` 弹出「需要安装命令行开发者工具」的图形
  对话框：这是 Xcode CLT 未装。**先停下报告老板**，由老板
  决定当场安装（点安装、等它完成，期间不要跑后面的命令）
  还是改期。不要用其他来路不明的 python 替代。

### 2.4 D 盘可读

```
ls /Volumes
```

- 在列出的卷里找到含 `caogao` 目录的那一个（NTFS 卷，
  macOS 原生只读挂载，卷名以实际显示为准，下称 DVOL）：
  `ls /Volumes/<DVOL>/caogao/IPSW` 应能看到 IPSW 文件。
- 找不到 D 盘：报告（可能该盘在 macOS 下未挂载），不要
  自行改磁盘设置。

## 3. 工作目录与工具包

```
mkdir -p ~/caogao-seed/out
cp /Volumes/<DVOL>/caogao/wp9/data-seed-tools.zip ~/caogao-seed/
cd ~/caogao-seed
shasum -a 256 data-seed-tools.zip
unzip -o data-seed-tools.zip
ls data-seed-tools/scripts data-seed-tools/drivers/DarwinBoot/Test
```

- shasum 必须等于第 1 节钉死的哈希，不符即停。
- 解压后两个目录应分别有：`make-data-seed.py`、
  `seed-data-grow.py`；`packed_ramdisk.py`。缺一即停。
- 后续命令的工作目录始终是 `~/caogao-seed/data-seed-tools`
  （第 5 节起）。先 `cd ~/caogao-seed/data-seed-tools`。

## 4. 取 OS 卷镜像

不要在 NTFS 卷上直接解压（只读且慢）。把 IPSW 拷到本地再解：

```
cd ~/caogao-seed
cp /Volumes/<DVOL>/caogao/IPSW/iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw .
unzip -o iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw '044-76040-038.dmg'
ls -l 044-76040-038.dmg
```

- 只取 `044-76040-038.dmg`——**这是 OS 卷**（解剖定名，
  decode_os.py 注明）。`044-76034-038.dmg` 是 SystemOS/
  cryptex 侧，本会话不用，不要拿错。
- 记录该 dmg 的大小（写进报告）。

## 5. 只读挂载 OS 卷并认准挂载点

```
hdiutil attach -readonly -nobrowse -noverify ~/caogao-seed/044-76040-038.dmg
ls /Volumes
for d in /Volumes/*/; do [ -f "$d/sbin/launchd" ] && [ -d "$d/private/var" ] && echo "OSMNT=$d"; done
```

- `-noverify` 只是跳过校验和扫描省时间，只读用途无碍。
- 第二条命令应恰好打印一行 `OSMNT=/Volumes/<名字>/`——
  这就是 OS 卷挂载点（下称 OSMNT，去掉尾部斜杠使用）。
- 分支处置：
  - 打印 0 行：把 `hdiutil info` 与 `ls /Volumes` 的输出
    原样报告，停下等指示（多半是挂载没成功或卷名异常）。
  - 打印多行：把全部输出报告，停下等指示，不要猜。
  - attach 报错：原样报告，不换参数重试。

## 6. 制作种子（本会话的核心，只许成功一次）

在 `~/caogao-seed/data-seed-tools` 目录执行这一条：

```
python3 scripts/make-data-seed.py --gib 8 --build 21H461 --skip-setup <OSMNT> ~/caogao-seed/out/data.dbr
```

参数都是定案，不要改：

- `--gib 8`：种子逻辑大小 8 GiB（2026-12-03 定案；脚本的
  稀疏打包使实际文件很小）。
- `--build 21H461`：OS 构建号，写进种子的迁移标记。
- `--skip-setup`：预置「设置已完成」标记（2026-12-03
  定案；盒子暂无显示路径，设置助理不可达）。
- `<OSMNT>`：第 5 节认准的挂载点（不带尾部斜杠）。

运行中预期：脚本内部依次 hdiutil 建 32 MiB APFS 卷、拷
/private/var 模板、打包、扩容；终端可能数分钟无输出，
属正常，不要中断（Ctrl-C 视为失败，按失败处置）。

**成功判据**：命令以一行 JSON 收尾，形如
`{"output": ".../data.dbr", "first_install": true, "preserve_for_future_builds": true}`。
见到这一行 = 种子已定型，**从此永不重跑本命令**。

**失败处置**（报错、traceback、或没有 JSON 行）：

- 把终端输出**全文**存下来报告（截图或复制文本）。
- 若 `~/caogao-seed/out/data.dbr` 不存在：本次没有产生
  种子，身份未定型——先报告，等 Muse 判完原因再决定
  是否原样重跑（只有 Muse 明确说了可以，才重跑）。
- 若 data.dbr 已存在但命令报错：视为可能已定型，
  **绝不删除、绝不重跑**，原样报告等指示。
- 典型小错先自查一次即可（只许查这一种）：OSMNT 填错
  （脚本会报 `not an IPSW OS volume`）——核对第 5 节
  结果后报告，仍等指示再重跑。

## 7. 读回 Data 卷 UUID（关键，不可省、不可猜）

种子文件是打包格式，先展开成稀疏 raw 再用系统工具读：

```
cd ~/caogao-seed/data-seed-tools
python3 - <<'EOF'
import sys
sys.path.insert(0, 'drivers/DarwinBoot/Test')
from pathlib import Path
import packed_ramdisk
blob = Path.home().joinpath('caogao-seed/out/data.dbr').read_bytes()
logical, extents = packed_ramdisk.regions(blob)
out = Path.home().joinpath('caogao-seed/data-raw.img')
with open(out, 'wb') as f:
    f.truncate(logical)
    for off, data in extents:
        f.seek(off)
        f.write(data)
print('logical bytes:', logical)
EOF
hdiutil attach -readonly -nobrowse -noverify ~/caogao-seed/data-raw.img
diskutil apfs list
```

- 在 `diskutil apfs list` 输出里找角色/名字为 **Data** 的
  卷，抄下它的 **UUID**（形如 `XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX`，
  原样照抄，大小写不改）。容器里应只有一个 Data 卷；
  若有多个或没有，输出全文报告、停下等指示。
- 展开脚本若报错：报告原文。不要改用其他工具猜 UUID。
- 读完卸载：`hdiutil detach` 掉 data-raw.img 对应的设备
  （attach 输出里有 /dev/diskN，照它 detach）。

## 8. 归档、报告与回传

1. 种子本体校验与留存：
   ```
   shasum -a 256 ~/caogao-seed/out/data.dbr
   ls -l ~/caogao-seed/out/data.dbr
   ```
   `~/caogao-seed/out/data.dbr` 是原件，在 Windows 侧落盘
   验完之前不要删、不要改名、不要移动。
2. 回传路线（二选一，按实际情况）：
   - 若 macOS 侧能写 NTFS（装有 Paragon 等驱动）：
     `cp ~/caogao-seed/out/data.dbr /Volumes/<DVOL>/caogao/wp9/data-seed-21H461.dbr`，
     拷完在该路径再跑一次 shasum 与原件比对，一致才算落盘。
   - 不能写：用 macOS 的浏览器把 `data.dbr` 与报告文件
     上传 Google Drive，给老板链接，由老板转 Muse；
     回 Windows 后再由 agent 下载落盘到
     `D:\caogao\wp9\data-seed-21H461.dbr` 并验哈希。
3. 会话报告（存 `~/caogao-seed/seed-session-报告.txt`，
   随 data.dbr 同路回传），逐项写全：
   - sw_vers 输出；家目录卷可用空间；
   - python3 与 xcode-select -p 的输出；
   - 工具包 shasum 结果；
   - 044-76040-038.dmg 的大小；OSMNT 的值；
   - 种子命令原文与结尾 JSON 行原文；
   - data.dbr 的大小与 sha256；
   - Data 卷 UUID（第 7 节读到的原文）；
   - diskutil apfs list 的完整输出（附在报告末尾）；
   - 任何异常与处置（没有就写「无」）。
4. 清理（报告与种子落盘确认后才做）：
   `hdiutil detach` 掉 OS 卷；删 `~/caogao-seed` 下的 IPSW
   副本、解压出的 dmg 与 data-raw.img（省空间）；
   **保留** `~/caogao-seed/out/data.dbr` 与报告，直到
   Windows 侧确认落盘验哈希完成（老板会转达）。

## 9. 切回 Windows 后的衔接（写给 Windows 侧 agent）

- 若种子走了 Drive 路线：下载到 `D:\caogao\wp9\`，
  命名 `data-seed-21H461.dbr`，certutil 验 sha256 与会话
  报告一致后，在 wp9-说明.txt 追加一段落盘记录。
- UUID 原文转交 Muse，作为 R26 构建的环境变量
  `XNU_OWNER_DATA_VOLUME_UUID` 使用——不要手抄改写，
  从报告文件复制。

## 10. 红线与异常速查

- 种子命令成功后永不重跑；失败且无输出文件时，也先报告
  再等 Muse 放行才可重跑。
- 不改任何参数（--gib / --build / --skip-setup / 路径）。
- 不动盒子、不写 TF 卡、不写 eMMC；本会话只读 IPSW、
  只写 macOS 本地工作目录与（可选）D 盘归档路径。
- 速查：python 弹窗要装工具 → 停，报告老板决定；
  OSMNT 认不准 → 停，报告输出；attach 报错 → 停，
  报告原文；种子中途断电/中断 → 按第 6 节失败处置，
  先看输出文件在不在，再报告。

—— 参考依据：scripts/make-data-seed.py 全文（参数、keybags
目录、拒绝覆盖、JSON 收尾）；drivers/DarwinBoot/Test/
packed_ramdisk.py（regions 展开接口；其 inspect 只给哈希
不给 UUID，故 UUID 走展开+diskutil 路线——v2 修正点）；
decode_os.py（OS dmg 定名 044-76040-038）；notes/62/65/71。
