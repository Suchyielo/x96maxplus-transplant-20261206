# tools/ 工具说明

本目录是会话中实际使用的脚本，均可直接运行（WSL + Windows PowerShell 混用，按注释中的路径约定）。
**所有脚本都不修改 eMMC**；写卡只写 SD，且写前会做摘要校验。

## 构建与校验

| 脚本 | 作用 | 关键参数 |
|---|---|---|
| `preflight.py` | 写卡前的 33 项一致性检查（FAT 目录、内核 sha、载荷大小、分区对齐等）。**每次写卡前必跑** | `--expect-kernel <sha8>` `--handmade-payload` |
| `make-handmade-payload.py` | 生成载荷（DarwinBoot + 内核 + ADT + 数据种子），可用 `ARGS_EXTRA` 注入内核启动参数 | `ARGS_EXTRA` `ADT` `SEED` `KERNEL` `SIZE_MIB` |
| `splice-payload.py` | 把载荷拼进卡的 FAT（更新 `uxboot.img` 条目），**不要用 dd 覆盖**（会冲掉 FAT 目录） | `splice-payload.py <基础卡> <载荷> <输出卡>` |
| `card-digests.py` | 打印写卡脚本要断言的两个摘要（整文件 + 前 126,877,696 B 前缀） | `card-digests.py <卡镜像>` |

## 串口

| 脚本 | 作用 |
|---|---|
| `serial-passive.ps1` | 被动抓取串口（零发送），按 `.stop` 文件停止 |
| `uboot-probe.ps1` | 上电窗口内连发 Ctrl+C 抢 U-Boot 提示符，再发一批 `md.l` |
| `uboot-batch.ps1` | 等串口出现（USB 断电重插会使设备消失）→ 抢提示符 → 逐条执行命令，**输出实时写盘**（最后一条挂死也不丢前面的结果） |
| `uboot-cmd.ps1` | 在已经停在提示符的盒子上执行一批命令（无抢提示符阶段） |
| `uboot-paint2.ps1` | 在提示符上把固件帧缓冲涂白并回读（判定扫描是否存活） |

### U-Boot 层注意事项（b130/b132 教训）

- `uxcfg2` 不是普通脚本，而是 **uImage 脚本**：`os=5, arch=22, type=6, comp=0`，
  载荷 = `[u32 文本长度][u32 0] + 文本`；`size`/`dcrc`/`hcrc` 必须一致，否则 `Bad header crc`
  （见 `uxcfg2-reference/b131-uboot-rst2.py` 的正确写法）。
- 进入命令行后 **外设不可访问**（`md.l 0xff63c01bc` → `Synchronous Abort`），但 **DDR 可读写**。
- Amlogic U-Boot 提示符：`g12a_u212_v1#`；`reset` 可让它回到正常启动（eMMC 的 Android）。

## uxcfg2-reference/

`b130-uboot-rst.py`（失败版本，留作对照）、`b131-uboot-rst2.py`（正确版本）、`uxcfg2-rst-probe.py`
——用于在 SD 卡 FAT 里的 `uxcfg2` 中插入 U-Boot 命令，**不动 eMMC**。
