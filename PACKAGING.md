# 打包、托管 GitHub 与自动升级发布指南

## 1. 免费托管到 GitHub（开启程序内自动升级）

利用 GitHub 公开仓库（Public）的 **GitHub Releases**（完全免费、无需 Token 即可让所有人在线检测与下载）：

1. 在 GitHub 新建一个 **Public** 仓库（例如 `你的用户名/svn-risk-guard`）。
2. 打开 `app_version.py`，把 `DEFAULT_GITHUB_REPO` 改为你的仓库：
   ```python
   DEFAULT_GITHUB_REPO = "你的用户名/svn-risk-guard"
   ```
   > 写死后打出的包发给任何人，对方打开控制中心就会默认自动检查你的 GitHub Releases，无需手动配置。
3. 推送源码到 GitHub（目录内已自带 `.gitignore`，自动忽略 `config.json`、API Key、日志、报告与本地缓存，防止私钥泄漏）：
   ```powershell
   git init -b main
   git add .
   git commit -m "Release v4.2.0"
   git remote add origin https://github.com/你的用户名/svn-risk-guard.git
   git push -u origin main
   ```
4. **发布新版本（两种方式任选其一）**：
   - **方式 A（全自动，推荐）**：直接推送版本号 Tag，内置的 `.github/workflows/release.yml` 会在免费 GitHub Actions Windows 环境自动运行测试、编译 EXE、生成 ZIP + `.sha256` 并发布 Release：
     ```powershell
     git tag v4.2.0
     git push origin v4.2.0
     ```
   - **方式 B（本地打包手动上传）**：双击 **`一键打包.bat`** 生成 `dist\SVN-Risk-Guard-4.2.0-Windows.zip` 和 `.sha256`，到 GitHub 仓库的 `Releases -> Draft a new release`，Tag 填 `v4.2.0`，把两个文件拖入附件发布即可。

> **重要**：只要 Release 附件包含 `SVN-Risk-Guard-<版本>-Windows.zip`（以及可选的 `.sha256` 校验文件），已安装用户的控制中心就会在顶栏弹出「发现新版本」，点击即可自动下载、SHA-256 校验、清理旧文件并重启升级。

---

## 2. 本地一键打包（直接发 ZIP 给同事）

双击 **`一键打包.bat`**，或在 PowerShell 执行：

```powershell
python -B -X utf8 .\package_release.py
```

输出到 `dist\` 目录：
- `SVN-Risk-Guard-<版本>-Windows.zip`（**分享给接收者解压或升级使用**）
- `SVN-Risk-Guard-<版本>-Windows.zip.sha256`（SHA-256 校验文件，供自动升级校验或人工核对，无需解压）

白名单打包自动排除所有本机私有数据（`config.json`、`repo_states.json`、`watch_states.json`、`audit_queue.sqlite3`、`svn_monitor.log`、`reports\`、缓存与备份目录）。分享前只需确认 `ai_rules.md` 适合公开或给同事使用。

## 3. 后续迭代发版步骤

1. 更新 `app_version.py` 的 `VERSION`，同步修改 `README.md` 首行标题与 `CHANGELOG.md` 顶部条目。
2. 提交代码并推送 `git tag v<VERSION> && git push origin v<VERSION>`（或本地打包上传到 GitHub Release）。
3. 已有用户打开控制中心点击顶栏「发现新版本」或「系统与运维 -> 检查更新 -> 立即下载并升级」即可零碎片自动升级。
