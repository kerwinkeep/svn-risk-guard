"""Compile the native launcher and create a Windows release ZIP with manifest.json."""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from app_version import VERSION


BASE = Path(__file__).resolve().parent
APP = "SVN Risk Guard"
LAUNCHER = APP + ".exe"
RELEASE_FILES = (
    "README.md", "安装须知.md", "INSTALL_GUIDE.md", "PACKAGING.md", "CHANGELOG.md",
    "requirements.txt", "app_icon.ico", "app_icon.png", "app_icon.svg", "ai_rules.md", "app_version.py",
    "install.bat", "一键安装.bat", "setup_env.ps1", "一键升级.bat", "upgrade.py", "updater.py",
    "verify.bat", "安装自检.bat", "一键打包.bat",
    "control_center.bat", "控制中心.bat", "uninstall.bat", "一键卸载.bat",
    "WatchDesktop.cs", "WebUiWindow.cs", "SVN_Risk_Monitor_Startup.cs", "package_release.py",
    "commit_watch.py", "watch_panel.py", "ui_theme.py", "ui_server.py", "audit_queue.py", "code_slicer.py",
    "control_center.py", "diagnostics.py", "installer_wizard.py",
    "main.py", "manual_checker.py", "model_catalog.py", "notifier.py", "progress_window.py", "report_generator.py",
    "risk_evaluator.py", "svn_listener.py", "system_manager.py", "url_handler.py",
    "web_ui/index.html", "web_ui/styles.css", "web_ui/app.js",
    "webview2/Microsoft.Web.WebView2.Core.dll",
    "webview2/Microsoft.Web.WebView2.WinForms.dll",
    "webview2/WebView2Loader.dll",
)


def validate_release_docs(base):
    readme = (base / "README.md").read_text(encoding="utf-8").splitlines()
    if not readme or readme[0] != f"# {APP} {VERSION}":
        raise ValueError(f"README.md must start with '# {APP} {VERSION}'.")
    changelog = (base / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    latest = next((line for line in changelog if line.startswith("## ") and line[3:4].isdigit()), "")
    if not latest.startswith(f"## {VERSION} · "):
        raise ValueError(f"The first version in CHANGELOG.md must be {VERSION}.")


def build_launcher(output, base=BASE):
    microsoft_net = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET"
    compilers = [microsoft_net / name / "v4.0.30319" / "csc.exe"
                 for name in ("Framework64", "Framework")]
    compiler = next((path for path in compilers if path.is_file()), None)
    if compiler is None:
        raise RuntimeError("Missing the .NET Framework C# compiler (csc.exe). See PACKAGING.md.")
    wv_dir = base / "webview2"
    wv_core = wv_dir / "Microsoft.Web.WebView2.Core.dll"
    wv_winforms = wv_dir / "Microsoft.Web.WebView2.WinForms.dll"
    if not (wv_core.is_file() and wv_winforms.is_file()):
        raise RuntimeError("Missing webview2 assemblies in webview2/.")
    with tempfile.TemporaryDirectory(prefix="svn-risk-guard-version-") as temp:
        metadata = Path(temp) / "BuildVersion.cs"
        metadata.write_text(
            f'using System.Reflection;\n'
            f'[assembly: AssemblyTitle("{APP}")]\n'
            f'[assembly: AssemblyProduct("{APP}")]\n'
            f'[assembly: AssemblyVersion("{VERSION}.0")]\n'
            f'[assembly: AssemblyFileVersion("{VERSION}.0")]\n'
            f'[assembly: AssemblyInformationalVersion("{VERSION}")]\n',
            encoding="utf-8", newline="\r\n",
        )
        subprocess.run([
            str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", "/codepage:65001",
            "/reference:System.Windows.Forms.dll",
            "/reference:System.Drawing.dll",
            "/reference:System.Web.Extensions.dll",
            f"/reference:{wv_core}",
            f"/reference:{wv_winforms}",
            f"/win32icon:{base / 'app_icon.ico'}",
            f"/out:{output}",
            str(base / "SVN_Risk_Monitor_Startup.cs"),
            str(base / "WatchDesktop.cs"),
            str(base / "WebUiWindow.cs"),
            str(metadata),
        ], cwd=base, check=True, timeout=60)


def build_manifest_payload() -> dict:
    managed = sorted({*RELEASE_FILES, LAUNCHER, "manifest.json"})
    return {
        "version": VERSION,
        "managed_files": managed,
    }


def write_package(output, base, launcher):
    manifest_bytes = (
        json.dumps(build_manifest_payload(), indent=2, ensure_ascii=False).replace("\n", "\r\n") + "\r\n"
    ).encode("utf-8")
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name in RELEASE_FILES:
            src = base / "ai_rules.default.md" if name == "ai_rules.md" and (base / "ai_rules.default.md").is_file() else base / name
            archive.write(src, f"{APP}/{name}")
        archive.write(launcher, f"{APP}/{LAUNCHER}")
        archive.writestr(f"{APP}/manifest.json", manifest_bytes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--output-dir", type=Path, default=BASE / "dist")
    args = parser.parse_args()
    try:
        validate_release_docs(BASE)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Build failed: {error}\n")
    release = args.output_dir.resolve()
    release.mkdir(parents=True, exist_ok=True)
    path = release / f"SVN-Risk-Guard-{VERSION}-Windows.zip"
    checksum_path = path.with_suffix(".zip.sha256")
    with tempfile.TemporaryDirectory(prefix="svn-risk-guard-build-") as temp:
        launcher = Path(temp) / LAUNCHER
        build_launcher(launcher)
        with tempfile.NamedTemporaryFile(dir=release, prefix=".release-", suffix=".zip",
                                         delete=False) as file:
            pending = Path(file.name)
        try:
            write_package(pending, BASE, launcher)
            digest = hashlib.sha256(pending.read_bytes()).hexdigest()
            pending.replace(path)
            checksum_path.write_text(f"{digest}  {path.name}\n", encoding="ascii", newline="\r\n")
        finally:
            pending.unlink(missing_ok=True)
    print(path)
    print(checksum_path)


if __name__ == "__main__":
    main()
