# 任务书：确认构建（覆盖包 v7）+ 探针 D（WP6 载荷打通验证）

发给在老板电脑（lingling）上执行的本地 Agent。背景：阶段 1 已完成（探针 C 第二轮跑通 SEC→DXE→BDS）。本轮验证 WP6：固件里新增 UniXNU 应用 + 注册器（UniXNUDxe）+ ramdisk 驱动（UniXNURamDiskDxe）+ 磁盘/FAT 驱动栈；boot 镜像的 ramdisk 字段这次装的是一个 4 MiB 的 FAT16 镜像，里面有 `\EFI\UniXNU\unixnu.toml`。目标是看固件把这条链打通：RamDiskDxe 从 /chosen 读到 ramdisk 并发布块设备 → FAT 挂载 → BDS 启 UniXNU 应用 → 应用读到 unixnu.toml。

本轮仍是两部分：第一部分确认构建（产物只核对尺寸，卡上不用）；第二部分探针 D 上机（卡上用 Muse 侧已校验的套件镜像，单一变量原则）。

## 安全边界（与前几轮相同，逐条遵守）

- 只写 TF 卡，不写 eMMC/CE_FLASH，不改 U-Boot 环境，不用 fastboot 刷写。
- 串口只接收、不发送（receive-only）；盒子裸板通电总时长控制在约 2 分钟内；无异常发热/异味要求照旧。
- 拔卡回滚验证照旧（无卡上电应正常进 LineageOS）。
- 卡上文件替换前先备份本轮之前的四件到 `D:\caogao\uxprobec\backup-probec-r2\`。

## 第一部分：确认构建（覆盖包 v7）

材料已由 Muse 放到 lingling 并在 Windows 侧核对过 SHA256：

- `D:\caogao\wp1-build\uefi-x96maxplus-overlay-v7.zip`（26,582 B，sha256 `35beab232ab7f39475b39f2143141b9d5ed71c1ebc64d19c367435575de9fdd6`，24 条目；本轮改动 = x96maxplus.dsc / x96maxplus.fdf / Include\DXE.inc / Include\APRIORI.inc 四个文件）

步骤与前轮相同：解压覆盖到 WSL 的 `~/uefi-x96maxplus` 对应路径，跑

```
python3 build_uefi.py -d x96maxplus -r DEBUG
```

验收：`SILICIUM_UEFI.fd` = **8,388,608 B**、`Mu-x96maxplus.img` = **350,208 B**（本轮镜像比上一轮大，因为 FV 里多了 UniXNU 应用等 7 个组件，属预期）、日志出现 `PROGRESS - Success`。构建日志存 `D:\caogao\wp1-build\build-probed-r1.log`。

## 第二部分：探针 D 上机

套件已由 Muse 放到 `D:\caogao\uxprobec\uxprobed-sdcard.zip`（369,313 B，sha256 `4239d4579af3c0ca95bb8d4e3790c6b2d333204899016a0f511199cb420af85d`），Muse 侧校验 38/38 全过。解压得四件，写入 TF 卡根目录（先备份旧四件，**不格式化**）：

| 文件 | 字节 | MD5 |
| --- | --- | --- |
| `cfgload` | 286 | `55eac14fb9284fa201f570247b5dc5ef`（与前轮同） |
| `uxcfg2` | 351 | `8934170de2d480d456de77dc0ad118e1`（与前轮同） |
| `uxdtb.img` | 94,504 | `b3d56cc0c9603ee3d9dcde5f1e5dc7cc`（与前轮同） |
| `uxboot.img` | **4,542,464** | `53ca7cb383825d579f36f6b5cee2ee05`（本轮新：固件 + FAT 载荷） |

写卡后逐件核对 md5 再上机。串口只接收采集 150 秒，日志存 `D:\caogao\serial-20261130-probed.log`（外加同名 -meta 说明）。

**预期日志进程**（供对照，不是必须逐字一致；如实记录实际即可）：

1. cfgload 两段横幅 → bootm 解压、跳入（与前两轮同）；
2. SEC 全程 → `SEC: FV decompressed (Success)` → DxeCore；
3. DXE 驱动加载约 30 个（比第二轮多出 UniXNURamDiskDxe、DiskIo、Partition、Fat、English、UniXNUDxe 等）；
4. 出现 `UNIXNURAMDISK: device tree at 0x…` 与 `UNIXNURAMDISK: initrd block device 0x… size 0x400000 (…)`（ramdisk 大小 0x400000 = 4 MiB）；
5. BDS 这次应先启名为 UniXNU 的启动项（由 UniXNUDxe 注册），出现 `UNIXNU: UniXNU … starting as firmware boot option`；
6. **关键行**：`UNIXNU: config: loaded \EFI\UniXNU\unixnu.toml` 与 `UNIXNU: config: 2 entries, …`；
7. 其后菜单倒计时（3 秒）→ 默认项"回固件"→ BDS 续行 → `[Bds] Unable to boot!` → BL30 suspend（与第二轮相同的收尾）。

注意：若出现 `UniXNUDxe: cannot write Boot…` 或 config 走了 built-in（`config: none found, using built-in configuration`、条目数 4），同样是有效结果，如实记录原文，不要重试改动。

## 回滚验证

拔卡无卡上电，确认 LineageOS 正常（`sys.boot_completed=1`），日志存 `D:\caogao\serial-20261130-probed-los.log`。

## 回报格式（照前轮）

构建表（字节/MD5）、卡四件 md5 核对结果、串口日志文件名/字节/md5、关键段原文（尤其第 4–6 步的实际行）、回滚结果、偏差与异常如实记录，另写一份 `D:\caogao\probed-说明.txt`。
