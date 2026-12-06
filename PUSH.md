# 推到 GitHub 的步骤

本目录（`C:\caogao1\cangku`）是整理好的**仓库副本**，结构与你现有私有仓库
`Suchyielo/x96maxplus-transplant` 一致，并已并入 2026-12-06 这轮的新材料。
确认无误后按下面步骤提交。

## 一、先检查（不联网）

```powershell
cd C:\caogao1\cangku
git init
git add -A
git status --short | Measure-Object -Line     # 看看要提交多少文件
git ls-files | Measure-Object -Line           # 目标：约 520 个文件、< 12 MB
```

体积检查（仓库**不应**出现这些）：

```powershell
Get-ChildItem -Recurse -File -Include *.img,*.macho,*.bin,*.efi,*.dbr,*.ipsw |
  Measure-Object Length -Sum
```

有命中说明 `.gitignore` 没生效，先修再提交。

## 二、提交

```powershell
git -c user.name="Suchyielo" -c user.email="<你的邮箱>" `
    commit -m "session 2026-12-06: tvOS 17.6.1 userland + display verdict b116-b132"
```

## 三、推到远端

**方式 1（推荐，覆盖式推送）**——如果远端仓库只有旧内容，且你接受以本地为准：

```powershell
git branch -M main
git remote add origin https://github.com/Suchyielo/x96maxplus-transplant.git
git push --force-with-lease origin main
```

**方式 2（保留远端历史）**——先拉远端再合并：

```powershell
git branch -M main
git remote add origin https://github.com/Suchyielo/x96maxplus-transplant.git
git fetch origin main
git rebase origin/main        # 有冲突时逐个解决（主要是 README.md/INVENTORY.md 的追加段）
git push origin main
```

推送时会用你机器上已保存的 GitHub 凭据（Git Credential Manager）；**不要**把 token 写进任何文件。

## 四、推送后核对

- 网页上确认新增目录：`docs/`、`analysis/vendor/`、`tools/`、`patches/`、`logs/session-2026-12-06/`
- 确认 `docs/display/VERDICT-b116-b132.md` 可读（这是本轮最重要的一篇）
- 确认没有 `.img` / `.macho` 等二进制混进去

## 五、本轮改动的文件清单（相对你原来的 ZIP）

| 动作 | 路径 |
|---|---|
| 改写 | `README.md`（新增「当前状态（2026-12-06 更新）」与目录地图新行） |
| 新增 | `docs/display/`（4 篇 + 终局结论 1 篇）、`docs/reports/`、`docs/upstream/` |
| 新增 | `analysis/vendor/`（`vendor-0.dts`、`env-strings.txt`、`README.md`） |
| 新增 | `tools/`（9 个脚本 + `uxcfg2-reference/` + `README.md`） |
| 新增 | `patches/`（112 个补丁脚本 + `README.md`） |
| 新增 | `evidence/SESSION-2026-12-06.md` |
| 新增 | `logs/session-2026-12-06/`（8 份关键日志） |
| 新增 | `PUSH.md`（本文件） |

原有 494 个文件全部原样保留，未做删改。
