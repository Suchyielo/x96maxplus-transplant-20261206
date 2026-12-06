# 任务书：探针 E —— DarwinBoot 首次上机（阶段 2 里程碑 4）

日期：2026-11-30。执行者：lingling 本地 agent。串口 COM5，115200 8N1。
本轮性质：**只换 TF 卡上的 uxboot.img 一个文件** + 串口采集。无构建、无刷写 eMMC。
固件与探针 D 第四轮同配置（DarwinBoot 不在固件内，它在载荷里由 UniXNU app 加载）。

## 交付物（先校验再动手）
`D:\caogao\uxprobec\uxprobee-sdcard.zip`，sha256 应为（见聊天转发文本）。
解压得 4 个文件，本轮只有 uxboot.img 是新的：
- `uxboot.img` 67,491,840 B，md5 `4a3068508a9d3230c645d7c9b8c740ed`（新）
- `cfgload` md5 `55eac14fb9284fa201f570247b5dc5ef`（与卡上相同，不必动）
- `uxcfg2` md5 `8934170de2d480d456de77dc0ad118e1`（同上）
- `uxdtb.img` md5 `b3d56cc0c9603ee3d9dcde5f1e5dc7cc`（同上）

## 步骤
1. 盒子断电。把卡上现有 `uxboot.img` 备份到 `D:\caogao\uxprobec\backup-probed-r4\`。
2. 用新 `uxboot.img` 覆盖卡上的同名文件；覆盖后回读 md5 校验一致。
   其余三个文件不要动（可回读 md5 确认未变）。
3. 接串口（COM5），开始采集；给盒子上电，冷启动全程记录。
   **本轮特殊**：固件预计会把控制权交给 DarwinBoot 并跳进 iPadOS 内核，
   交接后盒子可能挂死、或输出一段 XNU 早期串口日志、或重启——都属预期分支，
   不要中途断电干预。采集到「上电后 120 秒」或「日志静止 30 秒」为止，然后断电。
4. 日志保存为 `serial-20261130-probee.log` 回传（含 md5）。
5. **回滚采集（本轮是关键轮次：首次内核交接，启动链形态变化）**：
   拔卡，上电，确认 LineageOS 正常启动，日志存 `serial-20261130-probee-rollback.log` 回传（含 md5）。

## 成功判据（按出现顺序，日志里逐项找）
1. UniXNU 读到新配置：`config: loaded \EFI\UniXNU\unixnu.toml`、`config: 3 entries, 1 drivers, …`
2. DarwinBoot 装机：`DARWINBOOT: loader v2 installed EL1`（EL 必须是 1）
3. 条目交接：`UNIXNU: boot: entry 'xnu-ipad'`、`UNIXNU: xnu: handing off 0 staged kext(s) to loader`
4. DarwinBoot 接管：`DARWINBOOT: ARM64 va=0xfffffff00527c000 pa=0x… entry=0x…`
5. `DARWINBOOT: command line: -v debug=0x14e`
6. `DARWINBOOT: inputs validated; exiting boot services` —— 出现即里程碑 4 达成，
   此后盒子行为（挂死/XNU 日志/重启）只记录不判读。

## 失败分支（同样是有效结果，原样回传日志即可）
- `UNIXNU: xnu: no loader protocol installed` —— DarwinBoot 驱动没装上
- `DARWINBOOT: unsupported inputs or exception level` —— EL 或条目形态问题
- `DARWINBOOT: boot refused: …` —— DarwinBoot 校验拒绝（后面的状态字关键）
- 菜单停住没自动进 xnu-ipad 条目 —— 配置解析问题
