# 任务书 — WP9 第七轮：RamBlock 带绑定回归（WP12a）

日期：2026-11-30。执行者：lingling 本地 agent。环境：WSL2 Ubuntu，
`~/unixnu-build/` 布局同第六轮。本轮目标：新仓库（RamBlock 回归 +
绑定配方）下 `build kernel` 全程通过，产出 kernel3 预链接内核。

## 输入（哈希不符停步）
- `wp9-round7-repos.tar.gz` sha256
  `972cf9c7587edabc76c9245b4ab8c70f88dfa03c9e4ca58030e9f97f75eb16b6`
- `interface-audit.json` sha256
  `170ceb5d3c37acfbb1712cecaefe44ab93cd7e919b717b2feade5c7100916dc9`
  （Muse 自产的存储 ABI 审计，派生方法见 notes/36）

## 步骤
1. 旧三仓库改名 `.r6` 备份；解压新三仓库就位（布局同第六轮）。
   interface-audit.json 放 `~/unixnu-build/inputs/` 备用。
2. 在 UniXNU 工作副本内依次跑（每步记 rc 与时间）：
   `./unixnu defconfig x96maxplus_defconfig -D ../UniXNU-x96maxplus`
   `./unixnu fetch -D ../UniXNU-x96maxplus`（预期基本无新下载）
   `./unixnu tree -D ../UniXNU-x96maxplus`
3. 放审计文件（tree 之后、build 之前）：
   `mkdir -p out/x96maxplus/ipados-17.7.11-21H461/x96maxplus/tree/build/storage-abi`
   把 inputs/interface-audit.json 拷为该目录下的 interface-audit.json，
   拷后在 WSL 内 sha256sum 复核一致。
4. `./unixnu build kernel -D ../UniXNU-x96maxplus`（无额外参数）。

## 预期停点（重要）
审计里有 14 个槽的 reference_name 为 null（须参考对象编译补齐）。
第 10 个 archive 步（build-virtio-mmio-bindings）**可能**因此失败：
若失败，**停步**，把 `logs/archive-10-build-virtio-mmio-bindings.log`
全文与报错贴进报告，不要改审计文件、不要改脚本、不要跳过该步。
其余步骤若失败同样停步报告原文。

## 成功判据与归档
- build kernel rc=0；`logs/prelink.log` 全文抄入报告。
- 归档到 `D:\caogao\wp9\kernel3-prelinked.macho` 与
  `kernel3-prelinked.json`（Windows 侧 Get-FileHash 复算）。
- 报告追加 `D:\caogao\wp9-说明.txt`「第七轮」：每步 rc/时间、
  status 输出中 RamBlock 行、archive 步清单（logs/ 目录列表）、
  bindings.json 是否生成（tree/build/ram-block/ 下）、归档哈希、
  磁盘余量。
