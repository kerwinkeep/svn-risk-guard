import os
import sys
import time
import json
import logging
import threading
import subprocess
import webbrowser

from svn_listener import SVNCommitInfo
from risk_evaluator import RiskEvaluator
from report_generator import ReportGenerator
from notifier import WindowsNotifier
from progress_window import AuditProgressWindow


class ManualChecker:
    """主动代码检查执行器 (支持本地改动增量审查与全项目广告专项审计)"""

    def __init__(self, config_path: str = None):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.config_path = config_path or os.path.join(base_dir, "config.json")
        self.config = self._load_config()

    def _load_config(self) -> dict:
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logging.error(f"Failed to load config: {e}")
        return {}

    def run_check_async(self, repo_path: str, audit_mode: str = "diff", tray_icon=None):
        t = threading.Thread(target=self.run_check, args=(repo_path, audit_mode, tray_icon), daemon=True)
        t.start()

    def run_check(self, repo_path: str, audit_mode: str = "diff", tray_icon=None):
        repo_path = os.path.abspath(repo_path)
        repo_name = os.path.basename(repo_path.rstrip(r"\/"))
        mode_display = "全项目广告专项审计" if audit_mode == "full_ad" else "最新本地改动审查"

        progress_win = AuditProgressWindow(repo_name, mode_display)
        progress_win.start()

        try:
            progress_win.update_progress(12, "正在扫描 SVN 工作副本状态与代码改动…")
            time.sleep(0.25)

            svn_bin = self.config.get("svn", {}).get("svn_binary", "svn")
            diff_text = ""
            changed_files = []

            res_diff = subprocess.run(
                [svn_bin, "diff"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
            if res_diff.returncode == 0 and res_diff.stdout.strip():
                diff_text = res_diff.stdout
                for line in diff_text.splitlines():
                    if line.startswith("Index: ") or line.startswith("+++ "):
                        p = line.split(maxsplit=1)[-1].strip()
                        if p not in [cf["path"] for cf in changed_files]:
                            changed_files.append({"action": "M", "path": p})

            if not changed_files or audit_mode == "full_ad":
                progress_win.update_progress(32, "正在检索广告核心逻辑与源码切片…")
                for root, dirs, files in os.walk(repo_path):
                    if any(k in root for k in [".svn", ".git", ".idea", "build", "gradle"]):
                        continue
                    for f in files:
                        if f.endswith((".kt", ".java")):
                            if any(k in f.lower() for k in ["ad", "billing", "pay", "splash", "main", "inter"]):
                                rel_f = os.path.relpath(os.path.join(root, f), repo_path)
                                changed_files.append({"action": "M", "path": rel_f})

            progress_win.update_progress(52, f"已定位 {len(changed_files)} 个核心源码文件，准备推理…")
            time.sleep(0.25)

            commit_info = SVNCommitInfo(
                repo_path=repo_path,
                revision=0,
                author="ManualTrigger",
                date=time.strftime("%Y-%m-%d %H:%M:%S"),
                message=f"[{mode_display}] 主动发起的项目代码深度审计",
                changed_files=changed_files,
                diff_text=diff_text,
            )

            model_name = self.config.get("llm_evaluator", {}).get("model", "deepseek-flash")
            progress_win.update_progress(72, f"{model_name} 正在进行风险推演…")

            evaluator = RiskEvaluator(self.config)
            result = evaluator.evaluate(commit_info)

            progress_win.update_progress(94, "正在生成 HTML 审计报告…")
            reporter = ReportGenerator(self.config.get("reports", {}).get("output_dir", "reports"))
            report_path = reporter.generate_html_report(commit_info, result)

            title_prefix = "广告专项审计" if audit_mode == "full_ad" else "代码改动审查"
            notifier_title = f"{title_prefix} · {repo_name}"
            notifier_msg = f"最高风险: {result.highest_level} | 点击查看 HTML 深度报告"
            auto_open_browser = bool(self.config.get("notifications", {}).get("auto_open_report_browser", True))

            WindowsNotifier.send_toast(
                title=notifier_title,
                message=notifier_msg,
                report_path=report_path,
                persistent=not auto_open_browser,
                tag=f"manual-{audit_mode}",
                group=repo_name,
            )

            if auto_open_browser:
                try:
                    webbrowser.open(f"file:///{report_path.replace('\\', '/')}")
                except Exception:
                    pass

            progress_win.update_progress(100, f"审计完成 · 综合风险: {result.highest_level}")
            time.sleep(0.45)
            progress_win.close()

        except Exception as e:
            import traceback
            print(f"[ERROR] Manual check error: {e}")
            traceback.print_exc()
            logging.error(f"Manual check error: {e}")
            progress_win.update_progress(100, f"审计中断：{e}")
            time.sleep(1.0)
            progress_win.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="SVN Risk Guard Manual Checker")
    parser.add_argument("--repo", type=str, required=True, help="SVN Repository Path")
    parser.add_argument("--mode", type=str, default="diff", choices=["diff", "full_ad"], help="Audit Mode")
    args = parser.parse_args()

    if not os.path.exists(args.repo):
        print(f"[ERROR] Specified repo directory does not exist: {args.repo}")
        sys.exit(1)

    checker = ManualChecker()
    checker.run_check(args.repo, args.mode)
