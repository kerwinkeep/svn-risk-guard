# SVN Risk Guard 4.3.0 — Windows Setup & Upgrade Guide

## 1. First-Time Install

1. Extract `SVN-Risk-Guard-4.3.0-Windows.zip` into a permanent writable folder (e.g., `D:\Tools`; the archive includes the top-level `SVN Risk Guard` folder).
2. Double-click **`一键安装.bat`** (`install.bat`). It checks and offers to install missing prerequisites automatically:
   - Python 3.11+ and `pywin32`
   - TortoiseSVN with Command Line Client Tools (`svn.exe`)
   - Microsoft Edge WebView2 Runtime (on Windows 10)
3. In the setup wizard, choose your SVN root directory, keep system integration enabled, and click **完成配置并启动守护服务**.
4. Run **TortoiseSVN → Show Log** once on your target working copy to cache SVN credentials.

## 2. Configure & Verify

Open Control Center from the tray shield icon and press `Ctrl+S` to save:

- **AI 审计引擎**: Pick a provider preset or custom `API Base URL`, enter `API Key`, click **同步模型**, select model & `Reasoning Effort`, and run **测试连通性**.
- **审计仓库 / 提交提醒 / 审计规则**: Review discovered working copies, optional author filter, remote commit watches (supports one-click `svn update` on desktop cards when bound to a working copy), and `ai_rules.md`.
- **Verify**: Click **立即自检** in **系统与运维** (or run `verify.bat`), then trigger one manual audit from **概览工作台**.

## 3. Upgrade & Uninstall

- **Online Update**: Click **检查更新** in the titlebar (or wait for the automatic startup check), then click **立即下载并升级**. Downloads are verified via SHA-256.
- **Offline ZIP Upgrade**: Click **导入本地 ZIP** in **系统与运维**, or drag a release `.zip` onto **`一键升级.bat`**.
- Upgrades preserve `config.json`, custom `ai_rules.md`, state/queue files, logs, and `reports/`, prune obsolete files via `manifest.json`, leave zero backup fragments, and roll back from `%TEMP%` on failure.
- **Uninstall**: Click **执行彻底卸载** in **系统与运维** (or run `uninstall.bat`), then delete the folder.
