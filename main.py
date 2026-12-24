import ctypes
import hashlib
import json
import logging
import os
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from audit_queue import AuditQueue
from notifier import WindowsNotifier
from report_generator import ReportGenerator
from risk_evaluator import RiskEvaluator
from svn_listener import SVNListener

from app_version import VERSION

BASE_DIR = Path(__file__).resolve().parent
DAEMON_MUTEX_NAME = "Global\\SVN_Risk_Guard_Daemon_Mutex"
MAX_ALERT_DELAY_SECONDS = 600
RETRY_DELAYS = (30, 120)
g_daemon_mutex_handle = None


def acquire_daemon_mutex() -> bool:
    global g_daemon_mutex_handle
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    g_daemon_mutex_handle = kernel32.CreateMutexW(None, True, DAEMON_MUTEX_NAME)
    last_error = ctypes.get_last_error()
    if not g_daemon_mutex_handle:
        raise ctypes.WinError(last_error)
    if last_error == 183:  # ERROR_ALREADY_EXISTS
        return kernel32.WaitForSingleObject(g_daemon_mutex_handle, 0) in (0, 0x80)
    return True


def load_config():
    with (BASE_DIR / "config.json").open(encoding="utf-8") as file:
        return json.load(file)


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(BASE_DIR / "svn_monitor.log", encoding="utf-8")],
    )


def enqueue_hook(args):
    # TortoiseSVN supplies PATH, DEPTH, MESSAGEFILE, REVISION, ERROR, CWD.
    if len(args) != 6 or not args[3].isascii() or not args[3].isdecimal() or not args[5]:
        return
    detected_at = time.time()
    revision = int(args[3])
    if not 0 < revision <= 2**63 - 1:
        return
    working_dir = Path(args[5]).resolve()
    repo = next((path for path in (working_dir, *working_dir.parents)
                 if (path / ".svn").is_dir()), None)
    if repo is None:
        return
    config = load_config()
    listener = SVNListener(config)
    key = os.path.normcase(str(repo))
    tracked = {os.path.normcase(path): path for path in listener.discover_repositories()}
    if key in tracked:
        queue = AuditQueue(BASE_DIR / "audit_queue.sqlite3")
        queue.enqueue(tracked[key], [(revision, detected_at)], "hook", detected_at)
        logging.info("Detected commit via hook: %s r%s", repo, revision)


def _format_commit_summary(message: str, max_len: int = 48) -> str:
    """Extract a single-line commit summary for toast notifications."""
    for raw_line in (message or "").splitlines():
        summary = " ".join(raw_line.split())
        if summary:
            if len(summary) > max_len:
                return summary[: max_len - 1].rstrip() + "…"
            return summary
    return ""


def _toast_group_for_repo(repo_path: str) -> str:
    """Build a stable per-repository toast group identifier."""
    repo_name = os.path.basename(repo_path.rstrip(r"\/")) or "repo"
    digest = hashlib.sha1(os.path.normcase(os.path.abspath(repo_path)).encode("utf-8")).hexdigest()[:6]
    return f"{repo_name}-{digest}"


def publish_assessment(commit, result, config, detection_delay, mark_done=lambda: None):
    if not result.has_risk:
        mark_done()
        return
    reporter = ReportGenerator(config.get("reports", {}).get("output_dir", "reports"))
    report_path = reporter.generate_html_report(commit, result)
    logging.info("Saved %s report for %s r%s: %s", result.highest_level,
                 commit.repo_path, commit.revision, report_path)

    # Persist completion before sending desktop effects, which cannot be retried safely.
    mark_done()
    notifications = config.get("notifications", {})
    if detection_delay is None or detection_delay > MAX_ALERT_DELAY_SECONDS:
        return
    if notifications.get("only_high_risk", False) and result.highest_level != "HIGH":
        return
    auto_open_browser = bool(notifications.get("auto_open_report_browser", False)) and result.highest_level == "HIGH"
    if notifications.get("toast_enabled", True):
        repo_name = os.path.basename(commit.repo_path.rstrip(r"\/"))
        toast_message = f"Revision: r{commit.revision} | 作者: {commit.author} | 风险: {result.highest_level}"
        summary = _format_commit_summary(commit.message)
        if summary:
            toast_message = f"{toast_message}\n{summary}"
        WindowsNotifier.send_toast(
            f"SVN 代码提交预警 [{repo_name}]",
            toast_message,
            report_path=report_path,
            persistent=(result.highest_level == "HIGH" and not auto_open_browser),
            play_sound=notifications.get("play_sound", True),
            tag=f"r{commit.revision}",
            group=_toast_group_for_repo(commit.repo_path),
        )
    if auto_open_browser:
        try:
            webbrowser.open(Path(report_path).resolve().as_uri())
        except Exception:
            logging.exception("Failed to open report for r%s", commit.revision)


def audit_job(job, config, mark_done):
    worker_started = time.time()
    listener = SVNListener(config)
    commit = listener.get_commit_info(job.repo_path, job.revision)
    if commit is None:
        mark_done()
        return
    committed_at = commit.timestamp()
    detection_delay = max(0, job.detected_at - committed_at) if committed_at is not None else None
    logging.info("Audit started: %s r%s source=%s committed_at=%s detected_at=%s "
                 "detection_delay_seconds=%s queue_delay_seconds=%.1f",
                 commit.repo_path, commit.revision, job.source, commit.date,
                 datetime.fromtimestamp(job.detected_at).astimezone().isoformat(),
                 round(detection_delay, 1) if detection_delay is not None else "unknown",
                 max(0, worker_started - job.detected_at))
    if not commit.diff_text.strip():
        logging.info("No text diff to audit for %s r%s", commit.repo_path, commit.revision)
        mark_done()
        return
    start = time.monotonic()
    result = RiskEvaluator(config).evaluate(commit)
    logging.info("Audit finished: %s r%s status=%s audit_seconds=%.1f",
                 commit.repo_path, commit.revision, result.highest_level, time.monotonic() - start)
    if result.highest_level == "INCOMPLETE":
        raise RuntimeError("Audit did not return a risk verdict")
    publish_assessment(commit, result, config, detection_delay, mark_done)


def audit_loop(queue, stopped):
    while not stopped.is_set():
        try:
            job = queue.next_job()
            if job is None:
                stopped.wait(0.5)
                continue
            try:
                audit_job(job, load_config(), lambda: queue.finish(job))
            except Exception as error:
                if job.attempts < len(RETRY_DELAYS):
                    delay = RETRY_DELAYS[job.attempts]
                    queue.retry(job, delay)
                    logging.warning("Audit retry in %ss: %s r%s: %s",
                                    delay, job.repo_path, job.revision, error)
                    continue
                logging.error("Audit incomplete after %s attempts: %s r%s: %s",
                              job.attempts + 1, job.repo_path, job.revision, error)
                queue.finish(job)
        except Exception:
            logging.exception("Audit worker failed")
            stopped.wait(3)


def main():
    setup_logging()
    if len(sys.argv) > 1 and sys.argv[1] == "--hook":
        try:
            enqueue_hook(sys.argv[2:])
        except Exception:
            logging.exception("Failed to queue TortoiseSVN post-commit event")
        return

    if not acquire_daemon_mutex():
        logging.warning("Another instance of SVN Risk Guard Daemon is already running. Exiting.")
        return

    pid_file = BASE_DIR / "svn_monitor.pid"
    pid_file.write_text(str(os.getpid()), encoding="ascii")
    stopped = threading.Event()
    try:
        config = load_config()
        listener = SVNListener(config)
        queue = AuditQueue(BASE_DIR / "audit_queue.sqlite3")
        worker = threading.Thread(target=audit_loop, args=(queue, stopped), daemon=True)
        worker.start()
        from commit_watch import watch_loop
        threading.Thread(target=watch_loop, args=(load_config, stopped), daemon=True).start()
        logging.info("SVN Risk Guard started (PID: %s, post-commit queue + server polling), version=%s",
                     os.getpid(), VERSION)
        while True:
            started = time.monotonic()
            try:
                config = load_config()
                listener.update_config(config)
                listener.check_for_new_commits(queue)
            except Exception:
                logging.exception("Polling iteration failed")
            interval = max(3, config.get("svn", {}).get("poll_interval_seconds", 10))
            time.sleep(max(0, started + interval - time.monotonic()))
    finally:
        stopped.set()
        pid_file.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

