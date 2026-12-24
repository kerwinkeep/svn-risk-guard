# SVN Risk Guard 4.2.2 — Windows Setup & Upgrade Guide

## 1. First-Time Install (Auto Environment Setup)

1. Extract `SVN-Risk-Guard-4.2.2-Windows.zip` into a permanent writable folder (e.g., `D:\Tools`; the archive includes the top-level `SVN Risk Guard` folder automatically).
2. Double-click **`一键安装.bat`** (`install.bat`). It automatically checks and offers to install/upgrade missing prerequisites via `winget` / official installers:
   - Python 3.11+
   - `pywin32` (with automatic mirror retry)
   - TortoiseSVN with Command Line Client Tools (`svn.exe`)
   - Microsoft Edge WebView2 Runtime (on Windows 10)
3. In the setup wizard, pick your SVN root/working copy folder, keep system integration enabled, and click **完成配置并启动守护服务**.
4. Open **TortoiseSVN -> Show Log** once on your target working copy so SVN credentials are cached for non-interactive polling.

## 2. Configure & Verify

Open Control Center from the tray shield icon and press `Ctrl+S` to save:
- **AI 审计引擎**: Choose a provider preset or custom OpenAI-compatible `API Base URL`, enter `API Key`, click **同步模型**, pick model & `Reasoning Effort`, and run **测试连通性**.
- **审计仓库 / 提交提醒 / 审计规则**: Review discovered working copies, optional author filter, remote commit watches, and `ai_rules.md`.
- **Verify**: Open **系统与运维** -> **立即自检** (or run `verify.bat`) and run one manual audit from **概览工作台**.

## 3. Online Auto-Update & Zero-Fragment Upgrade

- **Online (GitHub Releases)**: Control Center automatically checks GitHub Releases on startup and displays an update pill in the titlebar (or open **系统与运维** -> **检查更新** -> **立即下载并升级**). Downloads are SHA-256 verified before applying.
- **Offline (Local ZIP)**: Click **导入本地 ZIP** in **系统与运维** or drag a release `.zip` onto **`一键升级.bat`**.
- Preserves `config.json`, custom `ai_rules.md`, state/queue files, logs, and `reports/`.
- Prunes obsolete files using `manifest.json`, leaves zero backup fragments in the install directory, rolls back automatically from `%TEMP%` on error, and relaunches the new version.
