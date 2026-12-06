# 任务书：WP9 lingling 阶段（工具链 + 首轮 build kernel）

日期：2026-11-30。执行方：lingling 本地 agent，全部工作在 **WSL2 Ubuntu** 内进行（默认用户 root）。目标：装好 UniXNU 的 Linux 工具链，并跑首轮 `./unixnu build kernel`，产出（或定位卡点）第一个预链接内核 `kernel.macho`。

背景：Muse 侧已验证 defconfig→fetch→tree 全通（同一设备仓库 + unixnu.lock）。本轮与 Muse 本地的 GICv2 后端编写并行——**ArmCpu 的 GICv2 缺口是运行时问题，不影响本轮编译**，不要因为它停下。

## 0. 输入文件（已由 Muse 推送到 `D:\caogao\wp9\`，先验哈希）

| 文件 | 大小 | sha256 |
|---|---|---|
| `wp9-repos-20261130.tar.gz` | 4,571 B | `56f0c50e2983b33c6421ba815c958aaa8a8d3cc13f5d7cf4d486e256c2df1934` |
| `kernel.macho`（原厂 kernelcache 的 LZFSE 解压件，**不是**最终产物） | 46,415,900 B | `25d98364738aa496cbff777ee515b6c49f833ffa58a0a3710c1039e52be382a7` |

哈希不符先报告，不要继续。

## 1. 摆仓库（WSL 内，全部放 ext4 的家目录，不要放 /mnt）

```sh
mkdir -p ~/unixnu-build/inputs
cp /mnt/d/caogao/wp9/kernel.macho ~/unixnu-build/inputs/
tar -xzf /mnt/d/caogao/wp9/wp9-repos-20261130.tar.gz -C ~/unixnu-build/
# 核心仓库：优先复用已有克隆（须为 fdf81eaa832ce5c850d3c53c698407aa722a4653）
git -C ~/UniXNU rev-parse HEAD   # 若 ~/UniXNU 不存在或版本不对，执行下一行全新克隆
# git clone https://github.com/UniXNU/UniXNU ~/UniXNU-src && git -C ~/UniXNU-src checkout fdf81eaa832ce5c850d3c53c698407aa722a4653
cp -a ~/UniXNU ~/unixnu-build/UniXNU    # 工作副本；源克隆只读，不要在里面构建
ls ~/unixnu-build/   # 应有 UniXNU、UniXNU-x96maxplus、UniXNU-s905x3-common、inputs 四项
df -h ~              # 记录剩余空间回传（后续 feeds+out 约 1 GB，工具链与 xnu 构建产物另计）
```

三仓库必须是同级目录（设备仓库用相对路径 `../UniXNU`、`../UniXNU-s905x3-common` 找另外两个）。

## 2. 装工具链（tmux 里跑，这一步最久）

```sh
cd ~/unixnu-build/UniXNU
python3 scripts/linux/setup-toolchain.py --print-packages > ~/unixnu-build/toolchain-packages.txt 2>&1
tmux new-session -d -s unixnu-setup 'cd ~/unixnu-build/UniXNU && scripts/linux/setup-toolchain.py > ~/unixnu-build/toolchain-setup.log 2>&1'
```

- 该脚本以 root 运行（WSL 默认 root，无需 sudo；若提示要密码，先报告不要猜）。
- 它要现编译一个打补丁的 clang，**耗时以小时计也有可能**，挂着跑即可；每 30 分钟看一眼 `tail ~/unixnu-build/toolchain-setup.log`，把进度（最后几行）记入说明。
- 完成后跑 `scripts/linux/setup-toolchain.py --check`，回传其完整输出。

## 3. 复现 Muse 侧三步（应全绿）

```sh
cd ~/unixnu-build/UniXNU
./unixnu defconfig x96maxplus_defconfig -D ~/unixnu-build/UniXNU-x96maxplus
./unixnu status        # 回传完整输出（应与 Muse 侧一致：四层 profile、六组件、patch 序、refer 钉单）
./unixnu fetch         # 约 700 MB，十几分钟量级
./unixnu tree
```

任一步失败：回传该步最后 50 行输出，不要自行改文件。

## 4. 首轮 build kernel（tmux 里跑）

```sh
tmux new-session -d -s unixnu-build 'cd ~/unixnu-build/UniXNU && ./unixnu build kernel -D ~/unixnu-build/UniXNU-x96maxplus --kernelcache ~/unixnu-build/inputs/kernel.macho > ~/unixnu-build/kernel-build.log 2>&1'
```

- 预期产物：`out/x96maxplus/ipados-17.7.11-21H461/x96maxplus/kernel/kernel.macho`。
- 成功：回传该文件的大小与 sha256，以及 `kernel-build.log` 的最后 30 行。
- 失败：回传 `kernel-build.log` 最后 50 行 + `out/x96maxplus/ipados-17.7.11-21H461/x96maxplus/logs/` 里第一个失败步骤的日志最后 50 行。**不要自行修改任何源码或配置**——失败原因由 Muse 判读后另行给修复轮次。
- 已知预期内的事：构建与 GIC 无关，不要去动 ArmCpu；`status` 里 `not reproducible: 1 local source` 是我方 SoC 本地源未钉 commit，已知且无害。

## 5. 回传物

- `D:\caogao\wp9-说明.txt`：各步结果、df 空间、--check 输出、status 输出、成功时 kernel.macho 的大小+sha256、失败时的日志摘录、每步实际耗时。
- 盒子本轮不用上电；不写卡、不动 eMMC。
