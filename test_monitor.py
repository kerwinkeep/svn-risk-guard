import base64
import logging
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import main
import notifier
import system_manager
from risk_evaluator import RiskAssessmentResult, RiskEvaluator
from svn_listener import SVNCommitInfo, SVNListener


class MonitorTests(unittest.TestCase):
    def test_poll_uses_server_project_history_instead_of_working_copy_last_change(self):
        listener = SVNListener({})
        listener._run_svn_cmd = Mock(return_value='<log><logentry revision="23" /></log>')
        self.assertEqual(listener.get_latest_revision("project"), 23)
        self.assertIn("HEAD:0", listener._run_svn_cmd.call_args.args[0])

    def test_range_can_distinguish_retry_from_a_valid_empty_response(self):
        listener = SVNListener({})
        listener._run_svn_cmd = Mock(side_effect=[None, "<invalid", "<log/>"])
        self.assertIsNone(listener.get_new_commits_for_repo("project", 1, 23))
        self.assertIsNone(listener.get_new_commits_for_repo("project", 1, 23))
        self.assertEqual(listener.get_new_commits_for_repo("project", 1, 23), [])

    def test_range_produces_only_metadata_in_revision_order(self):
        listener = SVNListener({})
        listener._run_svn_cmd = Mock(return_value="""<log>
          <logentry revision="4"><paths><path action="M">/project/a</path></paths></logentry>
          <logentry revision="2"><paths><path action="M">/project/b</path></paths></logentry>
        </log>""")
        result = listener.get_new_commits_for_repo("project", 2, 4)
        self.assertEqual([commit.revision for commit in result], [2, 4])
        self.assertEqual(listener._run_svn_cmd.call_count, 1)

    def test_automatic_no_risk_has_no_report_or_alert(self):
        commit = SVNCommitInfo("project", 23, "user", datetime.now(timezone.utc).isoformat(), "test")
        with patch.object(main, "ReportGenerator") as reporter, patch.object(main.WindowsNotifier, "send_toast") as toast, patch("webbrowser.open") as browser:
            main.publish_assessment(commit, RiskAssessmentResult(False, "NONE"), {}, 0)
            reporter.assert_not_called()
            toast.assert_not_called()
            browser.assert_not_called()

    def test_old_risks_are_saved_without_desktop_interruptions(self):
        commit = SVNCommitInfo("project", 23, "user", "2026-01-01T00:00:00Z", "test")
        with patch.object(main, "ReportGenerator") as reporter, patch.object(main.WindowsNotifier, "send_toast") as toast, patch("webbrowser.open") as browser:
            report = reporter.return_value.generate_html_report
            main.publish_assessment(commit, RiskAssessmentResult(True, "HIGH"), {}, 3600)
            report.assert_called_once()
            toast.assert_not_called()
            browser.assert_not_called()

    def test_fresh_high_risk_alert_honors_sound_and_browser_settings(self):
        commit = SVNCommitInfo("project", 23, "user", datetime.now(timezone.utc).isoformat(), "test")
        config = {"notifications": {"play_sound": False, "auto_open_report_browser": False}}
        with patch.object(main, "ReportGenerator") as reporter, patch.object(main.WindowsNotifier, "send_toast") as toast, patch("webbrowser.open") as browser:
            reporter.return_value.generate_html_report.return_value = "report.html"
            main.publish_assessment(commit, RiskAssessmentResult(True, "HIGH"), config, 0)
            self.assertEqual(toast.call_count, 1)
            self.assertFalse(toast.call_args.kwargs["play_sound"])
            self.assertTrue(toast.call_args.kwargs["persistent"])
            browser.assert_not_called()

    def test_fresh_high_risk_auto_open_disables_reminder_and_sets_toast_identity(self):
        commit = SVNCommitInfo(
            "project",
            23,
            "user",
            datetime.now(timezone.utc).isoformat(),
            "v3.23: 接入旅程通知推送引擎\n1. details",
        )
        config = {"notifications": {"play_sound": True, "auto_open_report_browser": True}}
        with patch.object(main, "ReportGenerator") as reporter, patch.object(main.WindowsNotifier, "send_toast") as toast, patch("webbrowser.open") as browser:
            reporter.return_value.generate_html_report.return_value = "report.html"
            main.publish_assessment(commit, RiskAssessmentResult(True, "HIGH"), config, 0)
            self.assertEqual(toast.call_count, 1)
            self.assertFalse(toast.call_args.kwargs["persistent"])
            self.assertEqual(toast.call_args.kwargs["tag"], "r23")
            self.assertTrue(toast.call_args.kwargs["group"].startswith("project-"))
            self.assertIn("v3.23: 接入旅程通知推送引擎", toast.call_args.args[1])
            self.assertEqual(browser.call_count, 1)

    def test_commit_summary_truncation_and_blank_handling(self):
        self.assertEqual(main._format_commit_summary(""), "")
        self.assertEqual(main._format_commit_summary("\n  \n  first   line \nsecond"), "first line")
        long_msg = "x" * 80
        truncated = main._format_commit_summary(long_msg)
        self.assertTrue(truncated.endswith("…"))
        self.assertLessEqual(len(truncated), 48)

    def test_notifier_embeds_sanitized_tag_group_and_logs_success(self):
        with patch("notifier.subprocess.run") as run_mock, self.assertLogs(level="INFO") as logs:
            sent = notifier.WindowsNotifier.send_toast(
                "Title",
                "Body",
                persistent=False,
                tag="r150112",
                group="中文项目名/" + "a" * 80,
            )
        self.assertTrue(sent)
        run_mock.assert_called_once()
        cmd = run_mock.call_args.args[0]
        encoded = cmd[cmd.index("-EncodedCommand") + 1]
        script = base64.b64decode(encoded).decode("utf-16-le")
        self.assertIn("$toast.Tag = 'r150112'", script)
        self.assertIn("$toast.Group = '", script)
        self.assertNotIn('scenario="reminder"', script)
        group_line = next(line for line in script.splitlines() if line.startswith("$toast.Group = "))
        group_val = group_line.split("'")[1]
        self.assertLessEqual(len(group_val), 64)
        self.assertRegex(group_val, r"^[A-Za-z0-9._-]+$")
        self.assertTrue(any("Sent Windows toast" in entry for entry in logs.output))

    def test_api_failure_cannot_be_reported_as_no_risk(self):
        commit = SVNCommitInfo("project", 23, "user", "", "", diff_text="+fun test() {}")
        config = {"llm_evaluator": {"full_context_audit": False}}
        with patch("urllib.request.urlopen", side_effect=TimeoutError("test")) as request:
            result = RiskEvaluator(config).evaluate(commit)
        self.assertEqual(result.highest_level, "INCOMPLETE")
        self.assertFalse(result.has_risk)
        self.assertIn("+fun test() {}", request.call_args.args[0].data.decode("utf-8"))

    def test_registry_hook_preserves_existing_scoped_hooks(self):
        scoped = "post_commit_hook\nC:\\a project\nother.exe\ntrue\nhide\nask\n"
        entry = ("post_commit_hook", "*", "risk guard.exe", "false", "hide", "ask")
        self.assertEqual(system_manager.with_risk_guard_hook(scoped, entry), scoped + "\n".join(entry) + "\n")
        self.assertEqual(system_manager.with_risk_guard_hook(scoped + "\n".join(entry) + "\n", entry, install=False), scoped)

