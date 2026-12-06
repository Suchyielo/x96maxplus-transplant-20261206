# patches/ 说明

本目录是各轮实验的**补丁脚本**（Python，针对 `MesonMmc.cpp` 或分析/构建工具），命名 `bNN-<主题>.py`，
`bNN` 即对应的启动轮次。所有脚本都支持 `--revert` 回滚，可重复应用。

> 早期 `b11`–`b37` 的脚本是 IPSW/内核分析、GPT 解析与早期补丁，留作历史；
> 与当前状态直接相关的是 **b90 起**（storage / display）与 **b109–b132**（持久化 / 显示攻坚）。

## 关键脚本（本轮会话）

| 脚本 | 轮次 | 目的 | 结果 |
|---|---|---|---|
| `b106-quiet-after-publish.py` | b106 | 根卷 publish 之后再静音 per-I/O 日志（修 APFS 初始化竞态） | ✅ 稳定基线的一半 |
| `b107-sd-data-store.py` | b107 | 用 SD 分区当 Data 存储 | 链接期重复符号 → 见 b108 |
| `b108-weak-store-stubs.py` | b108 | 把 `native_ufs_store_*` 桩改成 `weak` | ✅ 已整理为上游项 ① |
| `b110-write-diagnostics.py` | b110 | SD 写路径诊断（状态/响应） | 定位到缺 `CMD_CFG_DATA_WR` |
| `b111-cmd-cfg-data-wr.py` | b111 | 补 `CMD_CFG_DATA_WR` BIT(19) + ACMD23 | 响应仍异常 |
| `b114-write-timeout-and-busy-poll.py` | b114 | 响应超时位 + 忙等 | `answers=0 silent=400` |
| `b115-busy-wait-ms.py` | b115 | 忙等改为 ms 级 | 写「成功」后卡静默 → 持久化暂停 |
| `b116`–`b127` | — | 显示线逐步探针（VPU/HHI/AO/复位/门控） | 全部排除，见 `docs/display/VERDICT-b116-b132.md` |
| `b129-fb-df.py` | b129 | 读/涂 DTS 真值帧缓冲 `0xdf800000` | 读全 0；涂后破坏启动 |
| `b130`/`b131-uboot-rst2.py` | b130/b131 | 在 SD 的 `uxcfg2` 里插入 U-Boot 命令 | b130 头 CRC 失败；b131 正确 |
| `b132-probe-shell.py` | b132 | 内核串口命令 shell（`d/r/w/v/f/g/h`） | 一次性探针通道（减少插拔） |

## 约定

- 每个脚本头部注释都写明：**为什么做、期望看到什么、危险在哪里**；
- 涉及硬件写入的脚本（`b122`、`b125`、`b127`）在注释中标注了「可能挂机」；
- 复现某轮：`python3 bNN-xxx.py` 打补丁 → 构建内核 → 组载荷 → `preflight.py` → 写卡。
