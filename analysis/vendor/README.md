# analysis/vendor — 本机厂商固件分析

来源：**用户自有设备的备份**（二手购入时的完整镜像与当前分区镜像），仅用于本机移植分析。
二进制体积大的文件（`boot.img`、`dtbo.img`、`*.bin`）不入库（`.gitignore` 已排除），
这里只保留**文本衍生品**与说明。

## 一、材料与结论

| 材料 | 事实 | 用途 |
|---|---|---|
| `env.img`（8 MB，U-Boot 环境） | `bootargs` 含 `logo=osd0,loaded,0x3d800000 vout=2160p60hz,enable hdmitx=0x2f,422,12bit`；`fb_addr=0x3d800000`、`fb_width=1920`、`fb_height=1080`、`display_width=3840`、`display_height=2160`、`display_bpp=16`、`outputmode=2160p60hz`、`hdmi_read_edid=1` | 说明厂商固件的显示默认值；**但 `fb_addr` 是静态值，运行时真值为 DTS 的 `0xdf800000`**（b124/b127 实测） |
| `mmcblk0boot0.bin` / `boot1`（各 4 MB） | 含完整 BL2/BL30/**BL31**/BL32/BL33 链（字符串 `BL31 ARB check`、`BL3x CHK`、`Amlogic-secure-boot-module-v0.4`） | 若走「补丁 bootloader」路线（路径 A），从这里反汇编 ATF/U-Boot |
| `boot.img`（16 MB，Android boot image） | uImage 头：`Linux-4.9.113`、**ARM32**、load `0x00108000`、comp=none；内含 ARM zImage（魔数 `0x016f2818`） | 厂商内核。zImage 内唯一 gzip 流解出 8.9 MB，但 `Linux version`/`amhdmitx`/`vpu` **零命中**、零字节占 21% → **载荷被加密/混淆，无法静态反汇编** |
| `boot.img` 的 second（82 KB，gzip） | 解压为 `AML_` 容器，内含 **4 份未压缩 g12a DTB**（`vendor-dtb-0..3.dtb`） | 见下 |

## 二、`vendor-0.dts` 给出的确定事实

```
io_vcbus_base { reg = <0xff900000 0x40000>; }        ← VPU/VCBUS 地址与 mainline 一致
vpu { compatible = "amlogic, vpu-g12a";
      clock-names = "vapb_clk","vpu_intr_gate","vpu_clk0","vpu_clk1","vpu_clk";
      clk_level = <0x07>; }                          ← 无 reg，驱动硬编码地址
amhdmitx { clock-names = "venci_top_gate","venci_0_gate","venci_1_gate","hdmi_vapb_clk","hdmi_vpu_clk";
           ic_type = <0x0a>; }
```

3 份 DTB 的 `compatible` 都是 `amlogic, g12a`（SM1 在厂商树里挂在 g12a 名下）。

## 三、`env-strings.txt`

从 `env.img` 提取的显示/启动相关环境变量全文（16 条），可直接核对上面的数值。

## 四、未入库（体积原因）

`boot.img`、`dtbo.img`、`vendor-dtb*.dtb/.bin`、`vendor-kernel*.bin`、`vendor-kernel.elf` 全部留在项目本地
`C:\caogao1\analysis\vendor\`。需要复现时用同一份设备备份重新提取（步骤见 `docs/display/VERDICT-b116-b132.md` 与
本次会话日志）。
