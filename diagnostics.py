"""Run a local installation check and write a shareable Markdown report."""
import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import NamedTuple


from app_version import VERSION

BASE = Path(__file__).resolve().parent


class Check(NamedTuple):
    status: str
    name: str
    detail: str


def probe(name, remedy, action):
    try:
        return Check("PASS", name, action())
    except Exception as error:
        return Check("FAIL", name, f"{remedy}（{type(error).__name__}）")


def read_config(path):
    try:
        with path.open(encoding="utf-8") as file:
            config = json.load(file)
    except FileNotFoundError:
        return None
    if not isinstance(config, dict) or any(
        section in config and not isinstance(config[section], dict)
        for section in ("svn", "llm_evaluator", "notifications", "reports", "author_filter")
    ):
        raise ValueError("Invalid configuration")
    return config


def render_report(checks):
    counts = " / ".join(f"{status} {sum(item.status == status for item in checks)}"
                        for status in ("PASS", "FAIL", "WARN", "SKIP"))
    rows = ["# SVN Risk Guard 安装自检", "", f"应用版本 {VERSION}", f"生成时间 {datetime.now().astimezone().isoformat(timespec='seconds')}",
            "", counts, ""]
    rows.extend(f"- **{item.status} · {item.name}** — {item.detail}" for item in checks)
    rows.extend(["", "报告只记录检查结果和处理办法。真实仓库和 AI 可以通过可选参数单独验证。桌面通知以真实风险提交的表现为准。", ""])
    return "\n".join(rows)


def local_smoke(svn, svnadmin):
    from audit_queue import AuditQueue
    from report_generator import ReportGenerator
    from risk_evaluator import RiskEvaluator
    from svn_listener import SVNListener

    with tempfile.TemporaryDirectory(prefix="svn-risk-guard-check-") as directory:
        temp = Path(directory)
        repo = temp / "repo"
        wc = temp / "working copy"
        conf_dir = temp / "svn-config"

        def run(*args):
            return subprocess.run(
                [str(arg) for arg in args], check=True, capture_output=True, timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

        def client(*args):
            run(svn, "--non-interactive", "--config-dir", conf_dir, *args)

        run(svnadmin, "create", repo)
        client("checkout", repo.as_uri(), wc)
        sample = wc / "sample.kt"
        sample.write_bytes(b"fun sample() = 1\r\n")
        client("add", sample)
        client("commit", "-m", "SVN Risk Guard local diagnostic", wc)

        config = {"svn": {"svn_binary": svn, "explicit_working_copy_paths": [str(wc)]},
                  "llm_evaluator": {"enabled": False}}
        listener = SVNListener(config)
        listener.repo_states_file = str(temp / "repo_states.json")
        listener.repo_states = {str(wc): 0}
        db = temp / "audit_queue.sqlite3"
        queue = AuditQueue(db)
        listener.check_for_new_commits(queue)
        job = AuditQueue(db).next_job()
        if job is None or job.revision != 1 or job.source != "poll":
            raise RuntimeError("The commit did not reach the persistent queue")
        commit = listener.get_commit_info(job.repo_path, job.revision)
        if commit is None or "fun sample() = 1" not in commit.diff_text:
            raise RuntimeError("SVN did not return the committed diff")
        result = RiskEvaluator(config).evaluate(commit)
        report = ReportGenerator(str(temp / "reports")).generate_html_report(commit, result)
        if result.highest_level != "NONE" or not Path(report).is_file():
            raise RuntimeError("Local audit or report generation did not succeed")
        queue.finish(job)
        if queue.next_job() is not None:
            raise RuntimeError("Queue item was not completed")

    return "临时 SVN 仓库提交、服务端版本发现、持久化入队、读取 Diff 和 HTML 生成均成功。"


def check_installed(config, checks, check_svn):
    import system_manager
    from svn_listener import SVNListener

    status = system_manager.get_service_status()
    if status["pid"] is None:
        checks.append(Check("FAIL", "后台守护", "打开控制中心并启动服务，然后重跑自检。启动失败时查看安装目录的 svn_monitor.log。"))
    else:
        checks.append(Check("PASS", "后台守护", "检测到正在运行的守护进程。"))

    listener = SVNListener(config)
    repos = listener.discover_repositories()
    if not repos:
        checks.append(Check("FAIL", "监控目录", "在控制中心添加含 .svn 的工作副本或其上级目录，并确认项目未被排除。"))
    else:
        checks.append(Check("PASS", "监控目录", f"发现 {len(repos)} 个 SVN 工作副本。"))
    if status["tortoisesvn_hook"]:
        checks.append(Check("PASS", "TortoiseSVN Hook", "已注册。实际触发以真实 TortoiseSVN 提交后的运行日志为准。"))
    else:
        checks.append(Check("WARN", "TortoiseSVN Hook", "使用 TortoiseSVN 时，可在控制中心安装提交后 Hook。其他提交入口使用轮询。"))
    if check_svn and repos:
        def read_head():
            for repo in repos[:3]:
                if listener.get_latest_revision(repo) is None:
                    raise RuntimeError("SVN log unavailable")
            return f"成功读取前 {min(3, len(repos))} 个工作副本的服务端项目日志。"
        checks.append(probe("真实 SVN 访问", "检查网络、凭据和原 URL。先在 TortoiseSVN 打开对应项目日志。",
                            read_head))
    else:
        checks.append(Check("SKIP", "真实 SVN 访问", "需要验证服务端权限时，运行 python diagnostics.py --check-svn。"))


def check_launcher_version():
    command = ("[System.Diagnostics.FileVersionInfo]::GetVersionInfo("
               "(Join-Path (Get-Location) 'SVN Risk Guard.exe')).ProductVersion")
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        cwd=BASE, check=True, capture_output=True, text=True, timeout=10,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.stdout.strip() != VERSION:
        raise ValueError("Launcher product version does not match the application")
    return f"启动器和 Python 程序版本均为 {VERSION}。"


def run_checks(check_svn=False, check_ai=False):
    checks = [Check("PASS", "Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")]
    if sys.version_info < (3, 11):
        return [Check("FAIL", "Python", "请安装 Python 3.11 或更新版本，并重新打开终端。")]

    def imports():
        import tkinter
        import win32com.client
        from win32com.propsys import propsys, pscon

        return f"Tk {tkinter.TkVersion} 和 pywin32 可导入。"

    checks.append(probe("窗口与快捷方式依赖", "确认 Python 安装包含 Tcl/Tk，并运行 python -m pip install -r requirements.txt。", imports))
    config = None
    try:
        config = read_config(BASE / "config.json")
    except (OSError, ValueError):
        checks.append(Check("FAIL", "安装配置", "config.json 无法读取。备份文件后检查 JSON 格式，或恢复有效配置。"))
    else:
        checks.append(Check("PASS" if config is not None else "WARN", "安装配置",
                            "已读取本机配置。" if config is not None else "尚未配置。双击一键安装.bat 后重新运行。"))

    required_files = (
        "SVN Risk Guard.exe", "app_icon.ico", "main.py",
        "ui_server.py", "web_ui/index.html", "webview2/WebView2Loader.dll",
    )
    missing = [name for name in required_files if not (BASE / name).is_file()]
    checks.append(Check("FAIL" if missing else "PASS", "安装文件",
                        "缺少 " + "、".join(missing) + "。请完整解压发布包。" if missing else "启动器、WebView2 组件、托盘图标和监控脚本齐全。"))
    if not missing:
        checks.append(probe("应用版本一致性", "启动器版本不可读或与 Python 程序不同，请完整解压同一个发布包。",
                            check_launcher_version))

    svn_setting = (config or {}).get("svn", {}).get("svn_binary", "svn")
    svn = shutil.which(svn_setting) if isinstance(svn_setting, str) and svn_setting else None
    svnadmin = shutil.which("svnadmin")
    if svn:
        def version():
            result = subprocess.run([svn, "--version", "--quiet"], check=True, capture_output=True,
                                    text=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
            value = result.stdout.strip()
            if not value or any(char not in "0123456789." for char in value):
                raise ValueError("Unrecognized SVN version")
            return value
        checks.append(probe("SVN CLI", "检查命令行工具、PATH 和控制中心的 svn_binary 设置。", version))
    else:
        checks.append(Check("FAIL", "SVN CLI", "安装 TortoiseSVN 的 command line client tools，重新打开终端并运行 svn --version。"))
    if svn and svnadmin:
        checks.append(probe("本地端到端", "确认 svn 与 svnadmin 可用，且 Windows 临时目录可写，然后重跑自检。",
                            lambda: local_smoke(svn, svnadmin)))
    else:
        checks.append(Check("SKIP", "本地端到端", "安装同时提供 svn 和 svnadmin 的命令行组件后重跑。"))

    if config is not None:
        try:
            check_installed(config, checks, check_svn)
        except Exception as error:
            checks.append(Check("FAIL", "已安装环境", f"检查控制中心的监控目录和 Windows 用户权限。（{type(error).__name__}）"))
    else:
        checks.append(Check("SKIP", "后台和 Hook", "完成安装后重跑以检查后台服务与 Hook。"))
    llm = (config or {}).get("llm_evaluator", {})
    if not llm.get("enabled", True) or not llm.get("api_key"):
        checks.append(Check("WARN", "AI 审计", "尚未启用 AI 或缺少 API Key。离线自检可继续，启用审计时在控制中心填入自己的 Key。"))
    elif check_ai:
        from system_manager import test_deepseek_api

        def ai_request():
            result = test_deepseek_api(
                llm["api_key"],
                llm.get("api_base", "https://api.deepseek.com"),
                llm.get("model", "deepseek-flash"),
                llm.get("thinking_level", "high"),
            )
            if not result["success"]:
                raise RuntimeError("API request failed")
            return "固定测试文本请求成功。"
        checks.append(probe("AI 连通性", "检查 API 地址、模型、Key、账户余额和网络。可在控制中心重新测试。", ai_request))
    else:
        checks.append(Check("SKIP", "AI 连通性", "需要验证当前 API 配置时，运行 python diagnostics.py --check-ai。"))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-svn", action="store_true", help="read real SVN logs from up to three working copies")
    parser.add_argument("--check-ai", action="store_true", help="send a fixed test prompt to the configured AI endpoint")
    parser.add_argument("--open-report", action="store_true", help="open the generated report in Notepad")
    args = parser.parse_args()
    logging.getLogger().setLevel(logging.CRITICAL)  # Only controlled diagnostics belong in the report.
    try:
        checks = run_checks(args.check_svn, args.check_ai)
    except Exception as error:
        checks = [Check("FAIL", "自检中断", f"检查 Python 环境、config.json 和运行权限后重新测试。（{type(error).__name__}）")]
    report = render_report(checks)
    output = BASE / "diagnostics-report.md"
    try:
        output.write_text(report, encoding="utf-8", newline="\r\n")
    except OSError:
        with tempfile.NamedTemporaryFile(prefix="svn-risk-guard-", suffix=".md", encoding="utf-8",
                                         mode="w", newline="\r\n", delete=False) as file:
            file.write(report)
            output = Path(file.name)
    print(report)
    print(f"报告位置 {output}")
    if args.open_report:
        subprocess.Popen(["notepad.exe", str(output)])
    return int(any(item.status == "FAIL" for item in checks))


if __name__ == "__main__":
    sys.exit(main())

