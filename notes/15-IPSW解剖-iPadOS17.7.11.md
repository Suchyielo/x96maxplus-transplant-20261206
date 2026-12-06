# notes/15 — iPadOS 17.7.11 IPSW 解剖（阶段 2 后半输入）

日期：2026-11-30。证据 E0038、结论 F0029。
用途：为 DarwinBoot 集成设计与首个真实载荷提供对表素材——UniXNU 的
ipados-17.7.11-21H461 profile 从 IPSW 取什么、以什么形态取，本文件逐项给出
实测值。素材在 `work/ipsw/`（IPSW 本体 + dissect_ipsw.py + extract/ 四件）。

## 1. 目标与身份验证（三重独立核对）
- 目标由 profile 本身指定（`profiles/os/ipados-17.7.11-21H461/profile.toml` 的
  [ipsw] 段）：iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw，product=iPad7,1，
  device_class=j120ap，chip_id=32785（0x8011，A10X），board_id=12（0x0C）。
- 下载：Apple CDN 原址，6,835,124,840 B（与 Content-Length 一致），
  整包 sha256 `c84ad24b6981a859eec499b1802be9ac593acfd3dc0a185a76d06e4d767a1451`
  （中途因运行时重启断过一次，curl -C 续传完成）。
- 核对一：BuildManifest 的 j120ap 身份（ApBoardID 0x0C / ApChipID 0x8011）存在，
  SupportedProductTypes = iPad7,1–7,4（本包覆盖 j120/j121/j207/j208 四板）。
- 核对二：profile [ipsw] 钉住的两个 dmg sha256 与实测逐一一致
  （044-76040-038.dmg `3f99b859…`、044-76034-038.dmg `b4908cde…`）。

## 2. profile 取材清单（fetch 四件）——实测形态
| 组件 | IPSW 内路径 | 文件大小 | IM4P 类型 | 载荷形态 |
|---|---|---|---|---|
| KernelCache | `kernelcache.release.ipad7` | 16,238,580 B | krnl（desc=KernelCacheBuilder_release-2674.140.2） | 载荷 16,238,508 B = **LZFSE 流**（bvx2 块、bvx$ 收尾），内含 Mach-O，**未加密** |
| DeviceTree | `Firmware/all_flash/DeviceTree.j120ap.im4p` | 35,260 B | dtre（desc=EmbeddedDeviceTrees-8408.142.2.700.2） | 载荷 35,192 B = **LZFSE 流**，内含 ADT 二进制 |
| StaticTrustCache | `Firmware/044-76040-038.dmg.trustcache` | 59,519 B | trst（desc="1"） | 载荷 59,496 B = **裸 trustcache 二进制**（头 `02 00 00 00` + UUID） |
| Cryptex1,SystemTrustCache | `Firmware/044-76034-038.dmg.trustcache` | 1,871 B | trcs（desc="1"） | 载荷 1,848 B = 裸 trustcache 二进制 |

注：IPSW 内成员均为**裸 IM4P**（SEQUENCE{IA5 "IM4P", IA5 类型, IA5 描述,
OCTET STRING 载荷}），无外层 IMG4 清单段——处理代码按此结构解析（已实测）。

## 3. 其余内容（清单级）
- OS（rootfs）= `044-76040-038.dmg`，5,157,406,069 B，manifest 的 OS 组件；
  profile **不取**它。本轮未打开其内部（APFS 形态/加密状态留阶段 3 议题）。
- Cryptex1 内容 = `044-76034-038.dmg`，3,303,014,400 B；另有 RestoreRamDisk
  `044-75545-038.dmg`（184,549,403 B）及 044-75209（186 MB）、044-75188（10 MB）两 dmg。
- zip 共 72 个成员；固件类（SEP/iBoot/LLB 等）均在，与本项目阶段 2 无关。

## 4. 与 profile 的对表结论（喂 DarwinBoot 集成设计）
- [ipsw] 段全部字段与实物一致（URL、product、build、device_class、chip/board、
  两个 dmg 钉子、四件 fetch 的路径）——profile 的取材契约成立。
- [kernel] 段显示 UniXNU 流程的内核是**自建**的（xnu 源码 DEVELOPMENT_ARM64_BCM2837
  + XnuPrelink 工具预链接，kernelcache_sha256 指自建产物）：IPSW 的原厂
  kernelcache 是被 fetch 的**供体/参照**，不是直接拿来启动的成品。此点决定
  阶段 2 后半的工作形态：DarwinBoot 要吃的 kernelcache 由 UniXNU 工具链组装，
  我方先做 DarwinBoot 集成（包路径问题，notes/14 §1）与 profile 流程复现，
  而非简单把原厂 kernelcache 塞进载荷。
- [payload] 的 trust_cache_sha256 两值（7416ca4f…/8900d6a9…）与实测的
  trustcache **文件**哈希、**IM4P 载荷**哈希均不一致——其所指应为 UniXNU
  载荷组装阶段的加工产物，确切所指待 DarwinBoot/载荷研读时定（开放项，
  非 IPSW 侧问题：manifest 摘要与 [ipsw] 钉子都已验过）。

## 5. 还缺
- LZFSE 解开 kernelcache/devicetree 看 Mach-O/ADT 本体（可选，非集成设计前置）。
- DarwinBoot 的载荷契约（它实际加载什么形态的 kernelcache/trustcache/ADT）
  ——下一工作包的研读主题，与本文件 §2/§4 对表。


## 更正（2026-11-30，E0040）
§4 原表述「UniXNU 的内核是自建的、原厂 kernelcache 是供体/参照」需修正一处关键事实：
profile [kernel] 的 `kernelcache_sha256` 经实测（LZFSE 解压 + fat 切片提取）**恰等于
IPSW 原厂 kernelcache 解压切片的 sha256（f18b4df8…）**。即该 profile 的内核管线以
原厂切片字节为锚：切片本身就是被钉住的管线工件，prelink/自建是其加工方式，
而非与原厂素材无关的另一套字节。此更正不改变 §5 的阶段划分（阶段 2 后半 =
DarwinBoot 集成 + 复现该管线），但探针 E 的内核文件因此可直接用原厂切片。
