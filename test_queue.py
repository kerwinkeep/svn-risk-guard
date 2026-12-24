import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main
from audit_queue import AuditQueue
from svn_listener import SVNListener


class QueueTests(unittest.TestCase):
    def test_restart_and_poll_hook_duplicates_keep_one_durable_job(self):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp, "queue.sqlite3")
            queue = AuditQueue(database)
            queue.enqueue(temp, [(21, 50), (22, 60)], "poll", 100)
            queue.enqueue(temp, [(21, 110)], "hook", 110)
            restarted = AuditQueue(database)
            job = restarted.next_job()
            self.assertEqual(job.revision, 21)
            self.assertEqual(job.detected_at, 100)
            restarted.retry(job, 60)
            self.assertEqual(restarted.next_job().revision, 22)
            restarted.finish(restarted.next_job())
            restarted.enqueue(temp, [(22, 120)], "hook", 120)
            self.assertIsNone(restarted.next_job())
            with patch("audit_queue.time.time", return_value=time.time() + 61):
                retry = restarted.next_job()
                self.assertEqual((retry.revision, retry.attempts), (21, 1))

    def test_poller_advances_only_after_queue_has_persisted_the_job(self):
        with tempfile.TemporaryDirectory() as temp:
            listener = SVNListener({})
            listener.repo_states_file = str(Path(temp, "states.json"))
            listener.repo_states = {"project": 19}
            listener.discover_repositories = Mock(return_value=["project"])
            listener.get_latest_revision = Mock(return_value=23)
            listener.get_new_commits_for_repo = Mock(return_value=None)
            queue = Mock()
            listener.check_for_new_commits(queue)
            self.assertEqual(listener.repo_states, {"project": 19})
            self.assertFalse(Path(listener.repo_states_file).exists())
            listener.get_new_commits_for_repo.return_value = []
            listener.check_for_new_commits(queue)
            self.assertEqual(listener.repo_states, {"project": 23})
            self.assertTrue(Path(listener.repo_states_file).exists())
            queue.enqueue.assert_not_called()

    def test_first_commit_after_empty_baseline_is_queued_and_survives_queue_error(self):
        from svn_listener import SVNCommitInfo

        with tempfile.TemporaryDirectory() as temp:
            listener = SVNListener({})
            listener.repo_states_file = str(Path(temp, "states.json"))
            listener.repo_states = {"project": 0}
            listener.discover_repositories = Mock(return_value=["project"])
            listener.get_latest_revision = Mock(return_value=1)
            listener.get_new_commits_for_repo = Mock(return_value=[
                SVNCommitInfo("project", 1, "me", "2026-11-25T03:00:00Z", "test")
            ])
            queue = Mock()
            queue.enqueue.side_effect = OSError("disk full")
            with self.assertLogs(level="ERROR"):
                listener.check_for_new_commits(queue)
            self.assertEqual(listener.repo_states, {"project": 0})
            queue.enqueue.side_effect = None
            listener.check_for_new_commits(queue)
            self.assertEqual(queue.enqueue.call_count, 2)
            self.assertEqual(listener.repo_states, {"project": 1})


@unittest.skipUnless(os.environ.get("SVN_RISK_GUARD_SVN_INTEGRATION") == "1",
                     "Set SVN_RISK_GUARD_SVN_INTEGRATION=1 to use svnadmin and svn")
class RealSvnTests(unittest.TestCase):
    def test_remote_history_without_local_update_and_hook_dedup(self):
        with tempfile.TemporaryDirectory(prefix="svn risk guard ") as directory:
            base = Path(directory)
            server = base / "server"
            svn_config = base / "svn config"
            watched = base / "watched working copy"
            editor = base / "editor working copy"

            def svn(*args, cwd=base):
                return subprocess.run(
                    ["svn", "--non-interactive", "--config-dir", str(svn_config), *map(str, args)],
                    cwd=cwd, check=True, text=True, encoding="utf-8", capture_output=True, timeout=20,
                ).stdout

            subprocess.run(["svnadmin", "create", str(server)], check=True, timeout=20)
            url = server.as_uri()
            svn("mkdir", f"{url}/project", f"{url}/unrelated", "-m", "create directories")
            svn("checkout", f"{url}/project", editor)
            svn("mkdir", "src", cwd=editor)
            code = editor / "src" / "sample.kt"
            code.write_bytes(b"fun sample() = 1\r\n")
            svn("add", code, cwd=editor)
            svn("commit", "-m", "add example", cwd=editor)
            svn("checkout", f"{url}/project", watched)

            config = {"svn": {"explicit_working_copy_paths": [str(watched)]}}
            listener = SVNListener(config)
            listener.repo_states_file = str(base / "state.json")
            listener.repo_states = {}
            queue = AuditQueue(base / "audit_queue.sqlite3")
            listener.check_for_new_commits(queue)
            self.assertEqual(listener.repo_states[str(watched)], 2)

            code.write_bytes(b"fun sample() = 2\r\n")
            svn("commit", "-m", "change example", cwd=editor)
            svn("mkdir", f"{url}/unrelated/new", "-m", "unrelated")
            # The watched working copy remains on r2, and a separate project is now at r4.
            self.assertEqual(svn("info", "--show-item", "revision", cwd=watched).strip(), "2")
            self.assertEqual(listener.get_latest_revision(str(watched)), 3)
            expected = listener.get_commit_info(str(watched), 3)
            self.assertIn("+fun sample() = 2", expected.diff_text)

            for filename in ("main.py", "app_version.py", "audit_queue.py", "svn_listener.py", "notifier.py",
                             "report_generator.py", "risk_evaluator.py", "code_slicer.py"):
                shutil.copyfile(main.BASE_DIR / filename, base / filename)
            (base / "config.json").write_text(json.dumps(config), encoding="utf-8", newline="\r\n")
            subprocess.run(
                [sys.executable, "-B", str(base / "main.py"), "--hook", "paths.txt", "3",
                 "msg.txt", "3", "error.txt", str(watched / "src")],
                cwd=watched, check=True, timeout=10,
            )
            self.assertIn("Detected commit via hook", (base / "svn_monitor.log").read_text(encoding="utf-8"))
            listener.check_for_new_commits(queue)
            job = queue.next_job()
            self.assertEqual((job.revision, job.source), (3, "hook"))
            with patch.object(main, "RiskEvaluator") as evaluator, patch.object(main, "ReportGenerator") as reporter, patch.object(main.WindowsNotifier, "send_toast") as toast:
                from risk_evaluator import RiskAssessmentResult

                evaluator.return_value.evaluate.return_value = RiskAssessmentResult(False, "NONE")
                main.audit_job(job, config, lambda: queue.finish(job))
                self.assertIn("+fun sample() = 2", evaluator.return_value.evaluate.call_args.args[0].diff_text)
                reporter.assert_not_called()
                toast.assert_not_called()
            self.assertIsNone(queue.next_job())

