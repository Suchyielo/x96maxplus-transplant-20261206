# macOS 会话书 v3：Data 种子缩容 8 GiB → 2 GiB（WP12c-4 续）

> 背景一句话：盒子上的 Data 卷可挂不可写——RamBlock 驱动对逻辑 >2 GiB 的种子只给读、写要板级持久 store（本板没有）；把种子缩到恰好 2 GiB 即走 RAM 稀疏路径、本次开机内可写（根因见 transplant notes/74）。卷 UUID 不变，内核不用重建。本会话只做缩容，不重做种子、不动原件。

## 0. 输入与工具
- 输入种子（二选一，先到先用，都须验哈希）：
  - macOS 侧保留原件 `~/caogao-seed/out/data.dbr`；
  - 或 NTFS 卷上的 `data-seed-21H461.dbr`（只读挂载，拷到 `~/caogao-seed/out/` 再用）。
  - 验：`shasum -a 256` 必须 = `b8bfae434c98c93c681716327d98ce900e05d84d78c81b6cf0d49ab916007628`，不符即停。
- 工具：把随书交付的 `shrink-data-seed.py` 放到 `~/caogao-seed/scripts/shrink-data-seed.py`（与既有布局一致：scripts/ 与 drivers/ 同级）；先跑 `python3 -m py_compile` 确认无语法错误。脚本源出 UniXNU 的 seed-data-grow.py 流程（attach/等待容器/校验同源），改动只有：允许缩、显式尺寸、截断打包、加卷 UUID 断言。

## 1. 执行（一条命令）
```
cd ~/caogao-seed
python3 scripts/shrink-data-seed.py --gib 2 \
  --expect-volume-uuid 64C39613-5089-4773-814D-D29709CA3200 \
  out/data.dbr out/data-seed-21H461-2g.dbr
```
期望：脚本打印 Volume UUID verified、Shrinking…，最后输出 JSON 报告，含 `container_uuid` = `16307480-B4EA-42DD-ADD4-B925C9073529`（不变）、`logical` = 2147483648、`container_bytes` 在 2 GiB − 64 MiB 与 2 GiB 之间。任何 sys.exit 报错即停、原文记录，不重试、不改用手工 diskutil 硬缩。

## 2. 独立复核（不靠脚本自报）
1. 对输出跑 inspect 等价检查：用 drivers/DarwinBoot/Test/packed_ramdisk.py 的 regions() 读 `out/data-seed-21H461-2g.dbr`，logical 必须 = 2147483648。
2. 把输出展开挂载（hdiutil attach 展开后的 raw 或按脚本同法），`diskutil apfs list` 确认：容器 UUID `16307480-…`、Data 卷 UUID `64C39613-5089-4773-814D-D29709CA3200`、容器容量约 2.0 GB。
3. 只读挂载 Data 卷，`ls` 抽查根目录：`keybags`、`mobile`、`containers` 三个目录在（内容存活证据）。抽查完卸载、detach。

## 3. 交付
- `data-seed-21H461-2g.dbr` 拷到 U 盘 FAT32（NO NAME）根目录，**在盘上重算 sha256** 并记录（Windows 侧将按此哈希收）。
- 会话报告 `shrink-session-报告.txt` 放 U 盘同目录：含输入哈希、命令原文、脚本 JSON 输出全文、第 2 节三项复核结果、新文件大小与 sha256、异常记录（无则写无）。
- 原件 `out/data.dbr` 与旧报告保留不动，等 Windows 侧落盘验哈希通过后再议清理。

## 4. 收尾状态
- 不删除任何既有文件；临时 raw 在脚本临时目录内自动清理。
- 完成后回报：新种子 sha256 + 报告已上 U 盘。
