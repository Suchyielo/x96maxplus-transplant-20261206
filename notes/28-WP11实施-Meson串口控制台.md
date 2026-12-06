# notes/28 — WP11 实施：Meson UART 内核控制台（pe_serial 后端）

日期：2026-11-30。承 notes/24（WP11 定界）。本文取代 24 里"SoC kit 平台件"
的路线假设——读源后确认真正的接法是 xnu 自带的 pexpert 串口后端表。
用途：给出控制台契约、补丁内容与主机侧验证结果。喂：lingling 第六轮
构建、探针 H 第二启判据。

## 1. 契约（xnu 钉版源 pexpert/arm/pe_serial.c 通读，1,279 行）
- 串口后端是编译期门控的函数表（struct pe_serial_functions：init /
  transmit_ready / transmit_data / receive_ready / receive_data /
  device）：APPLE_UART、PI3_UART、VMAPPLE_UART、DOCKCHANNEL_UART。
- 我方构建配置 BCM2837 的平台头（pexpert/pexpert/arm64/BCM2837.h:24）
  只定义 PI3_UART；serial_init() 的 PI3 分支要找 DT 节点 "gpio"/"aux"，
  我方 ADT 没有 → **现状是零个后端注册、serial_init 返回 false**，
  这正是交接后串口全静默的内核侧原因（与 F0035/F0038 的观察一致）。
- 注册模式（VMAPPLE 分支为模板）：serial_init 里 SecureDTFindEntry
  找名为 "uart0" 的节点 → 读 "reg"（uintptr_t 对，**相对 SoC 基址**，
  pe_arm_get_soc_base_phys()）→ ml_io_map(soc_base + reg[0], reg[1])
  → register_serial_functions()。
- 我方 ADT 的 /arm-io/uart0 已就位（WP7/WP8）：name="uart0"，
  reg = <0x803000, 0x18>（相对 arm-io 0xff000000，生成器已做相对化，
  本日实测 ADT 字节确认），compatible="amlogic, meson-uart"（APPLE
  分支只认 "uart-1,samsung"，不会误注册）。
- serial_device_t 是 one-hot 枚举（protos.h）：0x20 空闲。

## 2. 实现（SoC 补丁 sm1-meson-uart-console.patch，106 行）
进 UniXNU-s905x3-common 的 patches/xnu/series（第三条）。改两文件：
- pexpert/pexpert/arm/protos.h：枚举加 SERIAL_MESON_UART=0x20。
- pexpert/arm/pe_serial.c：VMAPPLE 段后加 MESON_UART 段（补丁内
  `#define MESON_UART 1`，自包含，只存在于打了我方 SoC 补丁的构建）：
  - transmit_ready = !(STATUS(+0x0c) & (1<<21))；transmit_data =
    32 位写 WFIFO(+0x00)——与固件 MesonUartSerialPortLib 的已证做法
    逐字同构（MmioWrite32 WFIFO、STATUS TX_FULL bit 21，E0025）。
  - init 为空：BL2/U-Boot/UEFI 已把该口跑在 115200 8N1 并活着交接，
    不拿未取证的波特率寄存器事实去冒险（本板唯一的控制台）。
  - receive_ready/receive_data 恒 0：RX 状态位无已取证定义（固件侧
    ConIn 同一笔债），先只出不进；has_irq 不设（轮询发送）。
  - serial_init 里加注册块，逐字仿 VMAPPLE 分支（找 uart0 → map →
    register）；节点不存在则不注册，无副作用。

## 3. 主机侧验证（2026-11-30）
- 补丁由 pristine feed 两文件机械生成（scratch git 仓 diff），
  `git apply --check` 对 pristine feed 通过。
- patches.plan = 62 条（原 61 + 本补丁）；kernel.preflight OK。
- 全序干跑：钉版 xnu（d8b8029 = xnu-10063.141.1）的 scratch 克隆上
  62/62 依次 git apply 成功；打完 pe_serial.c 含 meson 后端 26 处
  引用、protos.h 含 SERIAL_MESON_UART。
- 全量编译在 lingling 第六轮（与 WP10 后端同轮）。

## 4. 遗留问题（真机轮回答，不预设）
- serial_init 被内核控制台管线调用并选中串口输出，是否还需额外
  boot-arg：现有 -v debug=0x14e 不动，第一发看结果；若交接后仍静默，
  先分清"后端没注册"（查 boot-progress 补丁在 serial_console.c 的
  打印是否出现）与"注册了但控制台没选中"两类，再动参数。
- RX 输入（shell/调试器键盘）待 RX 状态位取证后另开小补丁。
