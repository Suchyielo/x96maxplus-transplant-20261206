# 任务书：探针 A —— 分阶段 bootm 检查 /chosen（+ 裸 FDT 接受度）

发给：运行在老板电脑（lingling，Windows 11）上的 AI agent
日期：2026-11-29
总原则：**检查型会话，只装载、不启动**。本任务只许运行下面白名单里的命令；**绝对不许发 `bootm go`，也不许跑无子命令的 `bootm 1080000`**（那会把内核启动起来，本任务只看 bootm 准备好的数据）。不写任何介质、不改 env。

## 1. 背景与要回答的问题

设计文档（移植项目 notes/04）已定第 1 层方案，其中最关键的未定项是交接契约：UniXNU 的 UEFI 靠 FDT `/chosen` 里的 `linux,initrd-start` / `linux,initrd-end` 找到 ramdisk 载荷。我们曾判断“Amlogic bootm 不写 /chosen”，但阶段 A 日志的新证据与之矛盾（bootm 打了 `Loading Ramdisk to d3cb5000, end d3e4b436`，内核随后释放了等量的 initrd 内存）。本探针直接把 bootm 准备好的 FDT 摊开看，一次定案：

- **问题 1**：bootm 完成 fdt 阶段后，它准备交出的 FDT 的 `/chosen` 里有没有 `linux,initrd-start/end`？值与 `Loading Ramdisk to` 的地址对不对得上？
- **问题 2**（顺带）：CE_FLASH 里 CoreELEC 的 `dtb.img` 是裸 FDT 还是多 DTB 容器？裸 FDT 能否过 bootm 的 multi-dtb 步骤？（决定以后我方固件 DTB 的打包格式。）

素材全部现成：CE_FLASH（mmc 1:15）上有 `losdtb.img`、`losboot.img`、`dtb.img`，只 fatload 读取，不需要任何新文件。

## 2. 通用规则

- 串口 COM5（CH340，115200 8N1），进提示符 `g12a_u212_v1#` 的方法与阶段 B 相同（上电后见 `Hit Enter` 发回车）。日志建议 `D:\caogao\serial-20261129-probeA.log`，meta 同前；两遍可以同文件连续记录，在 meta 里标清分界。
- **分两遍、每遍单独上电**：每遍进提示符后只跑该遍的白名单，跑完立即断电（staged bootm 的状态断电即清）。每遍通电控制在 3 分钟内（U-Boot 无温控）。
- 某条命令报错就**原样记录并停该遍**，不要换命令 improvisation、不要重试别的路径；报错本身就是数据。
- `fdt print` 只许带 `/chosen` 路径（整树打印太长，没必要）。

## 3. 第一遍：losdtb + losboot（回答问题 1）

在提示符下逐条发（每条等输出结束、回到提示符再发下一条）：

```
fatload mmc 1:15 1000000 losdtb.img
fdt addr 1000000
fdt print /chosen
fatload mmc 1:15 1080000 losboot.img
bootm start
bootm loados
bootm ramdisk
bootm fdt
```

然后：

1. 在 `bootm fdt` 的输出里找 **`Loading Device Tree to <地址>, end <地址>`** 一行，记下那个地址（上次实测是 1ffe5000，本次以实际打印为准）。
2. 发（地址换成第 1 步记下的实际值）：

```
fdt addr <实际地址>
fdt print /chosen
```

说明：

- 第 2、3 条是对原始 losdtb 的对照探针：losdtb.img 是多 DTB 容器，`fdt addr` 大概率报 magic 错误——**报错属预期**，记录后跳过第 3 条继续；若意外成功，则把它的 `/chosen` 原样记录（这是 bootm 加工前的基线）。
- `bootm ramdisk` 阶段应打印 `Loading Ramdisk to <起>, end <止>`，这两个值是最后与 /chosen 对账的基准，务必在说明里抄录。

## 4. 第二遍：dtb.img + losboot（回答问题 2）

断电冷却片刻，重新上电进提示符，逐条发：

```
fatload mmc 1:15 1000000 dtb.img
fdt addr 1000000
fdt print /chosen
fatload mmc 1:15 1080000 losboot.img
bootm start
bootm loados
bootm ramdisk
bootm fdt
```

判读要点（写说明时用）：

- `fdt addr 1000000` 成功 = `dtb.img` 是裸 FDT（U-Boot 能直接认它的头）；报错（bad magic 之类）= 它是容器格式。两种结果都记原文。
- staged bootm 过程中盯 multi-dtb 相关行（`Amlogic multi-dtb tool` / `Single dtb detected` / 报错）：dtb.img 能一路走完 `bootm fdt` 不报错 = 这种 DTB 形式可被接受；中途报错就停在那条，记录报错行。
- 若第二遍也顺利走到 `bootm fdt` 之后，可再补发一次 `fdt addr <本遍打印的地址>` + `fdt print /chosen`（可选，不强求）。

## 5. 禁止事项（硬约束）

- 不许 `bootm go`、不许无子命令的 `bootm`、不许 `booti`/`go` 等任何会把控制权交出去的命令。
- 白名单之外不发任何命令（包括 setenv/saveenv/mmc write/erase/fatwrite/fdt set/fdt resize——`fdt` 只许 addr 与 print 两个子命令）。
- 不动文件、不动接线；3.3V 不接。

## 6. 交付物

1. **原始串口日志** `D:\caogao\serial-20261129-probeA.log`（+ meta），未删改。
2. **简短说明**，必须包含：
   - 第一遍：`Loading Ramdisk to` 的起止值；最终 `fdt print /chosen` 的**全文**；losdtb 的 `fdt addr` 结果（成功/报错原文）。
   - 第二遍：dtb.img 的 `fdt addr` 结果原文；staged bootm 走到哪一步、有无 multi-dtb 报错（抄报错行）。
   - 每遍通电时长、有无异常发热。

## 7. 判读参考（正式分析由老板和 Muse 做）

- 第一遍 /chosen 里有与 ramdisk 落点一致的 initrd 起止 → bootm 确实写 /chosen，第 1 层交接自动成立，F0012 的旧判断将被正式更正。
- /chosen 为空或没有 initrd 属性 → 旧判断成立，转入设计文档 §5 的备选方案（脚本写 /chosen 或打包期写死）。
- 第二遍决定固件 DTB 的打包格式（裸 FDT 直用 / 必须多 DTB 容器）。
