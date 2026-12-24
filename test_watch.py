import base64
import subprocess
from notifier import WindowsNotifier
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from commit_watch import CommitWatch, authors, card_key, matches, valid_url


class WatchTests(unittest.TestCase):
    def test_repo_display_identity(self):
        first = card_key("https://SVN.example.org:443/team/%E6%B5%8B%E8%AF%95/")
        self.assertEqual(first, card_key("https://svn.example.org/team/测试"))
        self.assertNotEqual(first, card_key("https://svn.example.org/other/测试"))
        self.assertNotEqual(card_key("https://svn.example.org/A"), card_key("https://svn.example.org/a"))
        self.assertFalse(valid_url("https://svn.example.org:abc/test"))

    @patch("commit_watch.WindowsNotifier.send_toast")
    def test_recreated_rule_reuses_card(self, toast):
        with tempfile.TemporaryDirectory() as tmp:
            w = CommitWatch(Path(tmp) / "watch.json")
            for key, url in [("old", "https://server/a"), ("new", "https://SERVER:443/a/"),
                             ("another", "https://server/b")]:
                rule = dict(id=key, url=url, enabled=True, mode="include", authors=["alice"])
                with patch.object(w, "scan", return_value=(4, [(4, "alice", "test")])):
                    w.poll(dict(commit_watches=[rule]))
            a, b, c = [call.kwargs["group"] for call in toast.call_args_list]
            self.assertEqual(a, b)
            self.assertNotEqual(a, c)

    def test_names(self):
        self.assertEqual(authors(" Ann，ann; Bob, 李明 "), ["Ann", "Bob", "李明"])
        for mode, match in [("include", True), ("exclude", False)]:
            r = dict(mode=mode, authors=["Ann"])
            self.assertEqual(matches(r, " ANN "), match)
            self.assertEqual(matches(r, "anna"), not match)
            self.assertFalse(matches(dict(r, authors=[]), "ann"))

    def test_url(self):
        self.assertTrue(valid_url("svn://host/repo"))
        self.assertFalse(valid_url("https://user:password@host/project"))
        self.assertFalse(valid_url("--config-dir"))

    @patch("commit_watch.WindowsNotifier.send_toast")
    def test_remote(self, toast):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            subprocess.run(["svnadmin", "create", str(repo)], check=True)
            url = repo.as_uri()

            def add(author, folder):
                subprocess.run(["svn", "--non-interactive", "--config-dir", tmp, "--username",
                                author, "mkdir", url + "/" + folder, "-m", folder],
                               check=True, capture_output=True)

            add("ann", "a")
            add("bob", "b")
            state = Path(tmp) / "watch.json"
            w = CommitWatch(state)
            a = dict(id="a", url=url + "/a", enabled=True, mode="include", authors=["ANN"])
            b = dict(id="b", url=url + "/b", enabled=True, mode="exclude", authors=["ann"])
            config = dict(commit_watches=[a, b], notifications=dict(only_high_risk=True, play_sound=False),
                          author_filter=dict(enabled=True, target_authors=["someone"]))
            w.poll(config)
            toast.assert_not_called()
            add("ann", "a/one")
            add("bob", "a/two")
            add("ann", "b/three")
            add("bob", "b/four")
            with patch.object(w.listener, "_run_svn_cmd", return_value=None):
                w.poll(config)
            self.assertTrue(w.states["a"]["error"])
            w = CommitWatch(state)
            w.poll(config)
            self.assertEqual({c.args[1].splitlines()[-1] for c in toast.call_args_list}, {"a/one", "b/four"})
            self.assertFalse(toast.call_args.kwargs["play_sound"])
            CommitWatch(state).poll(config)
            self.assertEqual(toast.call_count, 2)
            a["enabled"] = False
            w.poll(config)
            add("ann", "a/paused")
            a["enabled"] = True
            w.poll(config)
            config["notifications"]["toast_enabled"] = False
            add("ann", "a/muted")
            w.poll(config)
            config["notifications"]["toast_enabled"] = True
            w.poll(config)
            self.assertEqual(toast.call_count, 2)
            for i in range(4):
                add("ann", f"a/batch{i}")
            w.poll(config)
            self.assertEqual(toast.call_count, 3)
            self.assertIn("a/batch3", toast.call_args.args[1])
            self.assertNotIn("a/batch2", toast.call_args.args[1])

    @patch("notifier.subprocess.run")
    def test_silent_windows_notification(self, run):
        WindowsNotifier.send_toast("title", "body", play_sound=False, suppress_popup=True)
        script = base64.b64decode(run.call_args.args[0][-1]).decode("utf-16-le")
        self.assertIn("$toast.SuppressPopup = $true", script)
        self.assertIn('<audio silent="true"/>', script)

    @patch("commit_watch.WindowsNotifier.send_toast")
    def test_burst(self, toast):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "watch.json"
            w = CommitWatch(path)
            rule = dict(id="one", url="https://example.org/a", enabled=True, mode="include", authors=["ann"])
            config = dict(commit_watches=[rule])

            def poll(t, *nums):
                entries = [(n, "ann", f"message-{n}") for n in nums]
                with patch.object(w, "scan", return_value=(nums[-1] if nums else 6, entries)), \
                        patch("commit_watch.time.time", return_value=t):
                    w.poll(config)

            poll(100, 1, 2)
            self.assertEqual(toast.call_count, 1)
            first = toast.call_args
            self.assertIn("message-2", first.args[1])
            self.assertFalse(first.kwargs["suppress_popup"])
            self.assertTrue(first.kwargs["play_sound"])
            poll(110, 3)
            poll(129, 4, 5, 6)
            self.assertEqual(toast.call_count, 1)
            poll(130)
            self.assertEqual(toast.call_count, 2)
            self.assertTrue(toast.call_args.kwargs["suppress_popup"])
            self.assertFalse(toast.call_args.kwargs["play_sound"])
            self.assertIn("message-6", toast.call_args.args[1])
            for attr in ("group", "tag"):
                self.assertEqual(first.kwargs[attr], toast.call_args.kwargs[attr])
            w = CommitWatch(path)
            poll(150, 7)
            self.assertEqual(toast.call_count, 2)
            poll(160, 8)
            self.assertTrue(toast.call_args.kwargs["suppress_popup"])
            poll(220, 9)
            self.assertEqual(toast.call_count, 4)
            self.assertFalse(toast.call_args.kwargs["suppress_popup"])
            poll(221, 10)
            config["notifications"] = dict(toast_enabled=False)
            poll(240)
            config["notifications"]["toast_enabled"] = True
            poll(270)
            self.assertEqual(toast.call_count, 4)


    @patch("commit_watch.WindowsNotifier.clear_watch")
    @patch("commit_watch.WindowsNotifier.send_toast")
    def test_update_boundary(self, toast, clear):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "server"
            wc = Path(tmp) / "checkout"
            subprocess.run(["svnadmin", "create", str(repo)], check=True)
            url = repo.as_uri() + "/project"

            def svn(*args):
                return subprocess.run(["svn", "--non-interactive", "--config-dir", tmp, *args],
                                      check=True, capture_output=True)

            def add(n, author="ann"):
                svn("mkdir", url + f"/dir{n}", "-m", f"commit{n}", "--username", author)

            svn("mkdir", url, "-m", "init")
            svn("checkout", url, str(wc))
            state = Path(tmp) / "states.json"
            rule = dict(id="watch", url=url, path=str(wc), enabled=True, mode="include", authors=["ann"])
            config = dict(commit_watches=[rule])

            def check(n, popup=True):
                self.assertIn(f"commit{n}", toast.call_args.args[1])
                self.assertEqual(toast.call_args.kwargs["suppress_popup"], not popup)

            w = CommitWatch(state)
            add(2)
            w.poll(config)
            check(2)
            add(3)
            w.poll(config)
            self.assertEqual(toast.call_count, 1)
            svn("update", str(wc))
            w.poll(config)
            clear.assert_called_once_with(card_key(url))
            self.assertEqual(toast.call_count, 1)
            add(4)
            w.poll(config)
            check(4)
            add(5)
            svn("update", str(wc))
            add(6)
            add(7, "bob")
            w.poll(config)
            check(6)
            self.assertEqual(toast.call_count, 3)
            add(8)
            w.states["watch"]["sent_at"] -= 80
            w.states["watch"]["matched_at"] -= 80
            w.poll(config)
            check(8, False)
            svn("update", "-r", "6", str(wc))
            w = CommitWatch(state)
            w.poll(config)
            check(8)
            self.assertEqual(toast.call_count, 5)
            w.poll(config)
            self.assertEqual(toast.call_count, 5)
            add(9)
            svn("update", str(wc))
            w.poll(config)
            self.assertEqual(toast.call_count, 5)
            add(10)
            toast.return_value = False
            w.poll(config)
            check(10)
            toast.return_value = True
            w = CommitWatch(state)
            w.poll(config)
            check(10)
            self.assertEqual(toast.call_count, 7)
            w.poll(config)
            self.assertEqual(toast.call_count, 7)
            self.assertNotIn("commit10", state.read_text("utf8"))
            rule.pop("path")
            config["svn"] = {"explicit_working_copy_paths": [str(wc)]}
            w = CommitWatch(state)
            svn("update", str(wc))
            add(11)
            w.poll(config)
            check(11)
            self.assertEqual(w.states["watch"]["local"], 10)
            self.assertEqual(toast.call_count, 8)


    @patch("notifier.subprocess.run")
    @patch.object(WindowsNotifier, "_update_card", return_value=True)
    def test_manual_close_card_and_center(self, card, run):
        kwargs = dict(group="watch-test", tag="latest", play_sound=False)
        self.assertTrue(WindowsNotifier.send_toast("中文仓库  ·  SVN 有新提交", "作者", **kwargs))
        card.assert_called_once_with("show", "watch-test", "中文仓库", "作者")
        script = base64.b64decode(run.call_args.args[0][-1]).decode("utf-16-le")
        self.assertIn("$toast.SuppressPopup = $true", script)
        WindowsNotifier.send_toast("中文仓库", "新内容", suppress_popup=True, **kwargs)
        card.assert_called_with("refresh", "watch-test", "中文仓库", "新内容")
        WindowsNotifier.clear_watch("test")
        card.assert_called_with("sync", "watch-test")
        card.reset_mock()
        WindowsNotifier.send_toast("审计", "风险报告", tag="r2", group="repo")
        card.assert_not_called()

    @patch("notifier.subprocess.run")
    @patch.object(WindowsNotifier, "_update_card", return_value=False)
    def test_card_not_visible_retries(self, card, run):
        self.assertFalse(WindowsNotifier.send_toast("测试", "内容", tag="latest", group="watch-test"))
        run.assert_not_called()

    @patch("commit_watch.WindowsNotifier.clear_watch")
    @patch("commit_watch.WindowsNotifier.send_toast")
    def test_local_commit_mixed_revision_synced_and_unpulled_teammate_still_alerts(self, toast, clear):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "server"
            wc = Path(tmp) / "checkout"
            subprocess.run(["svnadmin", "create", str(repo)], check=True)
            url = repo.as_uri() + "/project"

            def svn(*args):
                return subprocess.run(["svn", "--non-interactive", "--config-dir", tmp, *args],
                                      check=True, capture_output=True)

            svn("mkdir", url, "-m", "init", "--username", "me")
            svn("checkout", url, str(wc))
            state = Path(tmp) / "states.json"
            rule = dict(id="watch", url=url, path=str(wc), enabled=True, mode="exclude", authors=["me"])
            config = dict(commit_watches=[rule])

            w = CommitWatch(state)
            w.poll(config)
            self.assertEqual(w.states["watch"]["local"], 1)
            self.assertEqual(w.states["watch"]["revision"], 1)

            # Local commit bumps file revision to r2 while root dir BASE remains r1 (mixed-revision WC)
            local_file = wc / "mine.txt"
            local_file.write_text("v1\n", encoding="utf-8")
            svn("add", str(local_file))
            svn("commit", str(wc), "-m", "my local commit", "--username", "me")
            w.poll(config)
            self.assertEqual(w.states["watch"]["revision"], 2)
            self.assertEqual(w.states["watch"]["local"], 2)
            toast.assert_not_called()

            # Teammate commits r3 remotely; I commit r4 locally without running svn update.
            # Working copy is still missing r3, so local must NOT advance to r4 and r3 MUST alert.
            svn("mkdir", url + "/teammate_dir", "-m", "teammate work", "--username", "rock")
            local_file.write_text("v2\n", encoding="utf-8")
            svn("commit", str(wc), "-m", "my second commit", "--username", "me")
            w.poll(config)
            self.assertEqual(w.states["watch"]["revision"], 4)
            self.assertEqual(w.states["watch"]["local"], 1)
            self.assertEqual(toast.call_count, 1)
            self.assertIn("teammate work", toast.call_args.args[1])

            # After full svn update, local matches remote r4 and clears card
            svn("update", str(wc))
            w.poll(config)
            self.assertEqual(w.states["watch"]["local"], 4)
            clear.assert_called_once_with(card_key(url))

    @patch("notifier.subprocess.run")
    @patch.object(WindowsNotifier, "_update_card", return_value=True)
    def test_working_copy_forwarded_to_card(self, card, run):
        wc = r"C:\AndroidProjects\DemoRepo"
        self.assertTrue(WindowsNotifier.send_toast(
            "DemoRepo  ·  SVN 有新提交", "alice  ·  r42\nfix",
            tag="latest", group="watch-demo", play_sound=False, working_copy=wc))
        card.assert_called_once_with("show", "watch-demo", "DemoRepo", "alice  ·  r42\nfix", wc)

