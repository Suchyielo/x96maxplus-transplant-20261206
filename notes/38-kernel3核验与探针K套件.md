# notes/38 — kernel3 核验与探针 K 套件（组装完成，待上机）

日期：2026-11-30 夜–12-01 凌晨。承 notes/36（WP12a）、notes/37（WP12b 干装）。

## 1. kernel3 回收与核验

- Tailscale 整传两度失败（运行环境重启打断于 85%、其后 broken pipe），
  改由老板经 Google Drive 中转：macho 51,109,888 B sha256 `5d12269f…`、
  json 16,981,296 B sha256 `5fdfad49…`，与第七轮 d 归档值逐项一致
  （十余秒下完；此通道本次显著优于 tailnet，记于 TOOLS 备忘待老板确认）。
- **绑定适用性**：kernel3 json 与 kernel2 json 对比——slide 同
  （−16777216）、original_sha256 同（f18b4df8…）、**extents 119 条
  逐条全等（va+size 零差异）**。审计/绑定派生自 kernel2 布局，对
  kernel3 原样成立；native_sha256 不同（预期：RamBlock+桩使原生核变大）。
- **DarwinBoot 契约双路解析**（本机 Mach-O 解析 + verify F 节独立转录）：
  base `0xfffffff00427c000`（与前两代同）、span `0x403A000`
  （67,346,432，+64 KiB）、entry pc `0xfffffff00741c488`、
  **entry offset `0x31A0488`**（比 kernel2 的 0x3198488 大 0x8000，
  任务书判据已按新值写）、components 30 + codeless 1、
  candidate_sha256 == 文件 sha256、abi_qualified False（已知状态）。

## 2. 套件组装（57/57）

- maker 必须带 `--adt-file ../probeF/kernel.macho.adt`（WP12b 全 ADT
  13,000 B，82eb7743…）；首跑漏带参数用了 maker 内置 216 B 旧边车，
  verify 两项 FAIL 当场拦截（ADT pin + RAMDisk 槽）——校验门按设计
  工作。带参重跑后 payload md5 `db04a0b8…`。
- uxboot 组装步骤此前无独立脚本（干装时临时拼装）：本次从已知良好
  产物机械反推出配方并验证（头页取 Mu 参考镜像、仅改 ramdisk_size
  与 mkbootimg 式 SHA-1 id、内核段逐字节同源、段页对齐零填充），
  固化为 `work/probeK/assemble_uxboot.py`。产物 uxboot.img
  63,297,536 B，md5 `6f4c16b8…`，几何终点 0x4CDD800（余量 2,238,464 B）。
- **verify_package_f 57/57 PASS**（含 F 节对 kernel3 的契约转录全过）。
- 套件 zip：9,974,577 B，sha256 `795af884…`，经 Muse 存储链接交付
  （有效期至 2026-12-03 00:14 CST）；任务书 `taskbook-probek.md`
  sha256 `117bc2b3…` 已 SCP 送 `D:\caogao\uxprobek\` 并远端验哈希。

## 3. 上机前置

- 唯一外部条件：**新 TF 卡**（旧卡 F/G/J 三轮文件级损坏，任务书已
  写明；无新卡时旧卡亦可执行但须在报告注明）。
- 结局预登记见任务书 §6（a–e）；(a) mountroot 尝试 = WP12b 成功。
