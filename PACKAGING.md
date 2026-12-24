# 打包与发布指南

## 1. 本地打包

前置条件：Windows 自带 .NET Framework 4.x（`csc.exe`）与仓库内 `webview2/` 程序集。

双击 **`一键打包.bat`** 或执行：

```powershell
python -B -X utf8 .\package_release.py
```

产物输出至 `dist\`：
- `SVN-Risk-Guard-<VERSION>-Windows.zip`：分发给用户安装或升级
- `SVN-Risk-Guard-<VERSION>-Windows.zip.sha256`：完整性校验文件

打包使用白名单机制，自动排除本机私有数据（`config.json`、状态/队列文件、日志、`reports\`、缓存与备份目录）；若存在 `ai_rules.default.md`，打包时自动以其作为发布包内的 `ai_rules.md`，避免带入本机私有规则。

## 2. GitHub Releases 自动发布与更新

1. 在 `app_version.py` 中配置公开仓库 `DEFAULT_GITHUB_REPO = "owner/repo"`，打包后的客户端即可开箱自动检查更新。
2. 发布新版本（二选一）：
   - **GitHub Actions 自动发布（推荐）**：推送 `v<VERSION>` 标签，`.github/workflows/release.yml` 自动运行单元测试、构建发布包并创建 GitHub Release：
     ```powershell
     git tag v<VERSION>
     git push origin v<VERSION>
     ```
   - **手动发布**：本地打包后，在 GitHub Releases 上传 `SVN-Risk-Guard-<VERSION>-Windows.zip` 与 `.sha256` 附件。

## 3. 发版检查清单

1. 更新 `app_version.py` 中的 `VERSION`。
2. 同步 `README.md` 首行标题为 `# SVN Risk Guard <VERSION>`，并在 `CHANGELOG.md` 顶部写入 `## <VERSION> · YYYY-MM-DD`（`package_release.py` 会强制校验）。
3. 提交变更并推送标签 `v<VERSION>`。
