# WP9 第十一轮任务书：MesonMmc 组件接入 + kernel7 构建

> 目的：把新组件 MesonMmc（Meson SM1 SD 主机块驱动，WP12c-1）
> 接入构建并产出 kernel7。本轮只构建、不上机；探针 L1 另行组包。
> 相对第十轮的全部变化：board.toml（include/archives 各加
> MesonMmc）、local.toml（加 MesonMmc 源 override）、defconfig
> （加 CONFIG_XNU_NATIVE_MESON_MMC=y）、device 补丁系列新增
> meson-mmc-personality.patch（设备系列 0→1 条，总补丁 63→64）、
> 新组件目录 MesonMmc-x96maxplus/、UniXNU 构建树 components.toml
> 追加一条目录条目（下 §2 原文）。RamBlock 保持第十轮原样。

## 1. 材料

`wp9-round11-repos.tar.gz`（与本任务书同目录，Muse 已 SCP 至
`D:\caogao\wp9\`）：
- 大小与 sha256 以随附验哈希为准：sha256
  `c1d82aef193ece9a104b40cfec576d52a40530ca3baabbad84cfa8338228dffc`
- 内容：`UniXNU-x96maxplus/`（新版设备仓）+
  `MesonMmc-x96maxplus/`（新组件：MesonMmc.cpp / README.md /
  AGENTS.md）。

## 2. 步骤

1. 旧设备仓备份为 `~/unixnu-build/UniXNU-x96maxplus.r10`；
   解压材料包到 `~/unixnu-build/`（覆盖 UniXNU-x96maxplus、
   新增 MesonMmc-x96maxplus，与既有目录同级）。
2. **构建树目录条目**：先备份 `~/unixnu-build/UniXNU/components.toml`
   为 `components.toml.r10`，再把下面整段**追加**到该文件末尾
   （一字不改）：
```toml

[[component]]
id = "MesonMmc"
repository_id = 0
kind = "driver"
function = "Meson SM1 SD/eMMC host block driver"
scope = "storage"
repository = "https://github.com/UniXNU/MesonMmc.git"
revision = "0000000000000000000000000000000000000000"
path = "drivers/MesonMmc"
hardware = ["Amlogic SM1 SD_EMMC"]
os_abi = ["ipados-17.7.11-21H461"]
board_dependencies = []
verified_devices = []
dependencies = []
source_files = ["MesonMmc.cpp"]
runtime_identifiers = ["MesonMmc", "MesonMmc.cpp"]
build_stage = "kernel"
build = ["build-arm-driver.py", "MesonMmc"]
outputs = ["build/meson-mmc/libMesonMmc.a"]
```
   追加后自检：`grep -c 'id = "MesonMmc"' components.toml` 应为 1。
3. 四步构建（WSL 内，与前轮同法）：
   `./unixnu defconfig -D ../UniXNU-x96maxplus`、
   `./unixnu tree -D ../UniXNU-x96maxplus`、
   `./unixnu status -D ../UniXNU-x96maxplus`、
   `./unixnu build kernel -D ../UniXNU-x96maxplus`，
   各步 rc 记录；日志存 `D:\caogao\wp9\`（前缀 r11）。
4. 产物改名归档：`kernel7-prelinked.macho` /
   `kernel7-prelinked.json` 放 `D:\caogao\wp9\`。

## 3. 验收门（任一不过即停手报告，不改代码不重试）

- status 输出含 `MesonMmc` 且标记为 local（源 override 生效）；
- 编号补丁总数 **64**（63 + 设备系列新 1 条）；
- build kernel rc=0；构建日志中出现 MesonMmc 的编译行
  （build-arm-driver.py MesonMmc 或 MesonMmc.cpp 字样），原文
  摘录进报告；
- 产物 strings 门：`MMC-DIAG` ≥1 次、`MesonMmc` 类名在位
  （报告实际计数）；
- prelink 不得出现 `Missing prelink dependency`；`runtime
  unqualified` 仍在属正常；
- **kernel7 确切字节数 + sha256 必须报告**（Muse 侧核 L1
  载荷尺寸）。

## 4. 报告（wp9-说明.txt 追加「第十一轮」）

- 四步 rc、status 的 MesonMmc 行、补丁总数；
- MesonMmc 编译行原文摘录；
- strings 计数（MMC-DIAG / MesonMmc）；
- kernel7 大小 + sha256、json 的 sha256；
- prelink.log 全文照录。
