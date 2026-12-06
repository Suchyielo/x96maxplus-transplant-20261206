# 任务书 · WP1 构建（uefi-x96maxplus 空 FD）— 给本地 agent

- 日期：2026-11-29。发自：Muse（好运来）。执行：老板电脑 lingling 上的本地 agent。
- 目的：验证移植项目阶段 1 的 WP1 验收门——**我们的 Amlogic 平台骨架能在 lingling 的 WSL2 里构建出一个空 FD**。这是纯 PC 侧任务，**不碰电视盒子**。
- 背景一句：骨架仓 `uefi-x96maxplus` 是 uefi-sheng@`4e782bdc` 的分叉，新增了 `Silicon/Amlogic/Sm1Pkg` 与 `Platforms/Amlogic/x96maxplusPkg`。构建形态与注意事项见项目 notes/09 与本任务书；原理细节不需要你判读，**你的职责是按步执行、原样回传日志与产物信息，报错不要自行改代码**（改代码由 Muse 判读后另行下达）。

## 0. 交付物与纪律

- 全部中间物放 `D:\caogao\wp1-build\`（Windows 侧）与 WSL 家目录 `~/`（构建树）；不要往 C 盘放文件。
- 每步把**完整输出**存成日志文件（文件名见各步），最后打包回传清单见 §6。
- 涉及安装的步骤（§2）**等老板点头后才执行**；只读核对（§1）可直接做。

## 1. 只读核对（先做，原样回传）

在 WSL（Ubuntu 24.04，已装于 D:\wsl）内执行并记录：

```bash
cat /etc/os-release | head -2
python3 --version
for t in clang llvm-ar aarch64-linux-gnu-gcc mono nasm ld.lld uuidgen git pip3; do
  command -v $t >/dev/null && echo "HAVE $t $($t --version 2>/dev/null | head -1)" || echo "MISS $t"
done
df -h / | tail -1
```

（已知情报：gcc/git/pip3/uuidgen 应在，clang/llvm/lld/mono/nasm 应缺——与实测不符就如实报告。）

## 2. 补装环境（须老板批准后执行）

```bash
sudo apt-get update
sudo apt-get install -y mono-devel build-essential lld uuid-dev nasm \
  gcc-aarch64-linux-gnu python3 python3-pip python3-venv clang llvm \
  gettext locales gnupg ca-certificates curl git
```

装完把 §1 的核对再跑一遍存日志。然后在构建树就位后（§3）执行 pip 依赖：

```bash
cd ~/uefi-x96maxplus
pip3 install -r pip-requirements.txt   # 若报 externally-managed，加 --break-system-packages 并注明
```

## 3. 构建树就位（WSL 内，家目录，不要放 /mnt）

```bash
cd ~
git clone --recursive https://github.com/UniXNU/uefi-sheng.git uefi-x96maxplus
cd uefi-x96maxplus
git checkout 4e782bdcb040f3e5b1754b7f11f28a75e1a98871
git submodule update --init --recursive
```

注意：该仓有 3 个深层 libspdm 测试子模块在上游记录处就是偏离/未初始化状态（已知情报，不用管、不要修）。核对：`git rev-parse HEAD` 必须等于上面的 pin；`git submodule status --recursive | grep -c '^[+-]'` 记录数字回传。

然后把覆盖包解开盖到树上（覆盖包由 Muse 提供，文件名与校验值如下，放 `D:\caogao\wp1-build\` 后从 WSL 侧拷入）：

- 文件：`uefi-x96maxplus-overlay.zip`（19,158 B，29 个文件）
- sha256：`1bdc8344938cbf3e1244e9017ec843682b4730ce23091803616c4ffdb3a5e149`

```bash
sha256sum /mnt/d/caogao/wp1-build/uefi-x96maxplus-overlay.zip   # 必须与上面一致，不一致停下来报告
cd ~/uefi-x96maxplus && unzip -o /mnt/d/caogao/wp1-build/uefi-x96maxplus-overlay.zip
ls Silicon/Amlogic Platforms/Amlogic Resources/Configs/x96maxplus.toml
```

再克隆 UniXNU（构建驱动要它的 package 路径；WP1 的 FD 里还没有它的组件，但路径必须存在）：

```bash
cd ~
git clone https://github.com/UniXNU/UniXNU.git UniXNU
cd UniXNU && git checkout fdf81eaa && git rev-parse HEAD   # 记录实际 HEAD 回传
```

## 4. 构建

```bash
cd ~/uefi-x96maxplus
export UNIXNU_ROOT=~/UniXNU
export CLANGPDB_AARCH64_PREFIX=aarch64-linux-gnu-
python3 build_uefi.py -d x96maxplus 2>&1 | tee /mnt/d/caogao/wp1-build/build-wp1.log
```

- 构建内部会先对 Mu_Basecore 打 5 个补丁（Resources/MuPatches）、跑完自动回滚——这是既定流程，不要干预。
- **失败是预期内的可能**：骨架第一次链接大概率会报缺库类/缺 PCD。原样回传完整日志即可，不要改任何源码、不要换参数重试超过 1 次（同一命令可因网络原因重试 1 次，注明）。

## 5. 产物清点（无论成败都做）

```bash
find ~/uefi-x96maxplus/Build -name '*.fd' -o -name 'BootShim.bin' 2>/dev/null | \
  while read f; do ls -l "$f"; done
ls -l ~/uefi-x96maxplus/*.img ~/uefi-x96maxplus/Build/*.img 2>/dev/null
tail -5 /mnt/d/caogao/wp1-build/build-wp1.log
```

## 6. 回传清单

1. §1 两轮核对日志（装前/装后）。
2. `build-wp1.log` 全文。
3. §3 的 HEAD 核对输出与子模块偏离计数。
4. §5 的产物清点输出（有 FD 就报路径与字节数）。
5. 一句话说明：哪一步停下的、停在什么报错（原文摘录关键行即可，判读由 Muse 做）。
