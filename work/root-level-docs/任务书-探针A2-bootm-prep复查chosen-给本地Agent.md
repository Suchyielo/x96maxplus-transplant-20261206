# 任务书：探针 A2 —— 加 `bootm prep` 后复查 /chosen

发给：运行在老板电脑（lingling，Windows 11）上的 AI agent
日期：2026-11-29
总原则：**检查型会话，只装载、不启动**。只许运行白名单命令；**绝对不许 `bootm go`，也不许无子命令的 `bootm`**。不写介质、不改 env。**逐条发送：每条命令等提示符回来再发下一条**（探针 A 第一遍的连发瑕疵不要重演）。

## 1. 背景与要回答的问题

探针 A（E0021/F0018）已证实：bootm 的 **fdt 阶段不写 /chosen**（losdtb 流程最终 FDT 无 /chosen 节点）。你提出的保留意见已被采纳：U-Boot 的 initrd 属性写入在 **OS_PREP 阶段**（`bootm prep`，`fdt_initrd()`），位于 fdt 之后、go 之前，探针 A 没覆盖。本探针就补这一步：

**唯一问题**：走完 `bootm prep` 后，最终 FDT 的 `/chosen` 里有没有 `linux,initrd-start` / `linux,initrd-end`，且与本遍 `Loading Ramdisk to` 的起止一致？

素材与探针 A 第一遍相同：CE_FLASH（mmc 1:15）的 `losdtb.img` + `losboot.img`。只做这一遍。

## 2. 步骤（提示符 `g12a_u212_v1#` 下逐条执行）

串口 COM5，进提示符方法同前。日志建议 `D:\caogao\serial-20261129-probeA2.log`，meta 同前。

**第一段：装载与 staged 到 fdt（与探针 A 第一遍相同，用于建立本遍基线）**

```
fatload mmc 1:15 1000000 losdtb.img
fatload mmc 1:15 1080000 losboot.img
bootm start
bootm loados
bootm ramdisk
bootm fdt
```

记下本遍的 `Loading Ramdisk to <起>, end <止>` 与 `Loading Device Tree to <地址>` 两行。然后做 prep 前基线检查（地址用本遍实际打印值）：

```
fdt addr <本遍 FDT 地址>
fdt print /chosen
```

（预期与探针 A 相同：`FDT_ERR_NOTFOUND`。若本遍不同，原样记录。）

**第二段：本探针的核心**

```
bootm prep
```

- 若 `bootm prep` 顺利执行完并回到提示符：直接进第三段。
- 若它报错提示阶段顺序问题（例如要求先走 cmdline/bdt）：**只许**按报错把 `bootm cmdline`（必要时再 `bootm bdt`）补发后重发一次 `bootm prep`，全部输出原样记录。若补发后仍报错，停，断电，在说明里写清报错原文——不要再试其他命令。

**第三段：prep 后复查**

1. 看 `bootm prep` 的输出里有没有新的 `Loading Device Tree to <地址>` 行：有就用新地址，没有就沿用第一段的地址。
2. 发：

```
fdt addr <当前 FDT 地址>
fdt print /chosen
```

3. 断电结束（全程通电控制在 3 分钟内）。

## 3. 禁止事项（硬约束）

- 不许 `bootm go`、不许无子命令的 `bootm`、不许 booti/go/reset 等交出控制权的命令。
- `bootm` 子命令白名单仅限：start、loados、ramdisk、fdt、prep，以及第 2 节所述条件下补发的 cmdline、bdt。
- `fdt` 只许 addr 与 print（且 print 只带 /chosen 路径）；不许 fdt set/resize 等写操作。
- 不动文件、不动接线；3.3V 不接。

## 4. 交付物

1. **原始串口日志** `D:\caogao\serial-20261129-probeA2.log`（+ meta），未删改。
2. **简短说明**，必须包含：
   - 本遍 `Loading Ramdisk to` 的起止值；
   - prep **前**与 prep **后**两次 `fdt print /chosen` 的**全文**；
   - `bootm prep` 的完整输出要点（有无报错、有无补发 cmdline/bdt、有无新的 FDT 地址行、任何提到 initrd 的行）；
   - 通电时长、有无异常发热。

## 5. 判读参考（正式分析由老板和 Muse 做）

- prep 后 /chosen 出现与 ramdisk 落点一致的 initrd 起止 → 完整 bootm 流程的 /chosen 交接成立，F0012 旧判断正式更正，第 1 层设计再无此项不确定性。
- prep 后仍无 → 旧判断成立，转设计文档 §5 的备选方案（脚本写 /chosen 或打包期写死地址）。
