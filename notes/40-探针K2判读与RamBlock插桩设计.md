# notes/40 — 探针 K2 判读与 RamBlock 插桩设计

日期：2026-12-01。承 notes/35（契约链）、36（审计）、39（K 判读）。
证据 E0061、结论 F0052。日志：work/probeK2/probek2.log（633 行）。

## 1. K2 判读（结局 b，实质进展）

- 尺寸修正生效：bootm 搬移成功，镜像尺寸律（F0051）再证。
- **kernel3 真机首跑**：DarwinBoot va/entry（0x31A0488）双中，XNU
  连续日志至 root 等待，旧签名与 panic 全 0。WP12a 的构建成果
  获真机半程闭环（内核本体与绑定未引发任何异常）。
- 存储链：终点仍是 Waiting on IOMedia/Apple_HFS；唯一增量是
  第 623 行 md0/rmd0 内存设备（恰为桩盘 2.5 MiB）。

## 2. md0 是谁（agent 问题 1 的前半）

`bsd/dev/memdev.c:705` 的 printf，调用者 `iokit/bsddev/
IOKitBSDInit.cpp:776`：BSD 初始化时读 gIODTPlane 的
/chosen/memory-map 的 "RAMDisk" 属性（两个 uintptr），
mdevadd 建 BSD 块/字符设备 md0/rmd0（打印的 03000000/0E000000
是 bdev/cdev 号，at 是 ptovirt 后的 VA，for 是 size<<12）。
这是原版 XNU 的存量行为（恢复 ramdisk 的 BSD 通道），与 IOKit
存储栈无关；生态的 mount 补丁在无 NATIVE_RAM_BLOCK 时也只是
拿它当 Data 后备（mdevlookup(0)）。**它证明了槽数据已入内核、
且经 start() 所用的同一 registry API 可读**——仅此而已。

## 3. NativeRamBlock 为何无痕（逐项排除）

已读全文：drivers/RamBlock/NativeRamBlock.cpp（717 行）、个性
补丁 patches/xnu/native-aes-personality.patch、DarwinBoot.c 的
ADT walker 与填充段（289–430、837–1005 行抽读）。

- 个性：IOClass=NativeRamBlock、IOProviderClass=IOResources、
  IOResourceMatch=IOBSD、IOMatchCategory=NativeRamBlock、
  IOProbeScore=1000。kernel3 二进制串检：完整个性文本在核内
  （与 NativeAES 块相邻）——**已编译入核，排除**。
- start() 的静默门（逐条对 K2 事实）：
  G2 /chosen/memory-map 不可读——memdev 同 API 读到，**排除**；
  G3 PackedRAMDisk 与 RAMDisk 双在 → 立即 false——DarwinBoot
  只填既有槽、我们的槽名是 RAMDisk（KeepPacked=FALSE），终局
  ADT 无 PackedRAMDisk，**排除**；
  G4 槽长 ≠16——构造即 16 且 memdev 按 16 读出正确尺寸，
  **排除**；
  G5 边界（phys/gPhysBase/gPhysSize）——DarwinBoot 放置在其实
  施窗口内（页对齐、DRAM 内），纸面全过，**未实证**（gPhys 值
  未在日志出现）；
  G1 IOBlockStorageDevice::start 失败——无理由，**未实证**。
- 存储栈：IOBlockStorageDriver、IOGUIDPartitionScheme、
  Apple_HFS 串均在 kernel3 内，IOStorageFamily 是组件——
  **组件缺失排除**。
- start() 全程零 IOLog（attachStore 的拒绝路径之外），失败全
  静默；registerService 后亦无日志。故现有证据无法区分：
  (i) 类未被实例化（个性匹配/metaclass 运行时注册问题——
  notes/36 挂账项的兑现形态恰是如此）；(ii) start 在 G5/G1
  静默退出；(iii) 已注册但下游（IOBlockStorageDriver→IOMedia
  →GUID 方案）无声失败（agent 问题 2/3 的域）。

## 4. 插桩设计（round 8 + 探针 K3）

- 方式：RamBlock 本地源覆盖（同 ArmCpu 的 local.toml [[source]]
  机制），分叉 = 生态源逐字复制 + 仅加诊断，diff 核验后交付。
- 插桩点（NativeRamBlock::start，编号 NRB-DIAG）：
  入口行；map 缺失行；packed/range 指针与长度行；双在拒斥行；
  解析后 phys/bytes/gPhysBase/gPhysSize 行；边界拒斥行（带值）；
  registerService 前 capacity 行。另在 reportMediaState /
  reportBlockSize / reportMaxValidBlock / doAsyncReadWrite
  加首调用行（静态计数），判别下游是否触达虚表。
- 判读分界：无入口行 → (i) 实例化层（转查 prelink 的 metaclass
  注册/个性目录）；有入口无注册行 → 按编号定门；有注册行 →
  (iii) 下游，按首调用行定触达深度。
- 构建：WP9 round 8（lingling WSL，defconfig 不变、tree 重建、
  build kernel 出 kernel4）；套件 = K2 仅换内核（载荷重打包、
  verify 全套 + 内核 pin 更新），探针 K3 单启 300 秒。
- 插桩代码先在本机以 feed 的 xnu 头做语法自检（防自证：不把
  语法错留给付费轮）。

## 5. 附带事项

- 卡：K2 轮读卡器返回 CBW 签名的故障经整分区格式化恢复，
  现卡仅含四件套件文件且回读合书，K3 可复用；uxboot1/2.img
  本地 probeH 有原件，卡上清除无损失。后续仍建议换新卡。
- 生态目录里 RamBlock 的 verified_devices 为空——此组件在
  钉版生态中无已验证设备，我们的根卷用法属首例，无先例可抄。
