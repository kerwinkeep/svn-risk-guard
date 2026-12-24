import os
import sys
import json
import tempfile
import time
import re
import fnmatch
import logging
import subprocess
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class SVNCommitInfo:
    repo_path: str
    revision: int
    author: str
    date: str
    message: str
    changed_files: List[Dict[str, str]] = field(default_factory=list)
    diff_text: str = ""

    def timestamp(self) -> Optional[float]:
        try:
            value = datetime.fromisoformat(self.date.replace("Z", "+00:00"))
            return value.timestamp() if value.tzinfo is not None else None
        except ValueError:
            return None


class SVNListener:
    """SVN 事件监听器 (支持精准多仓库工作副本发现、排除模式过滤与状态检测)"""

    def __init__(self, config: dict):
        self.update_config(config)
        self.repo_states_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo_states.json")
        self.repo_states = self._load_repo_states()
        self.svn_failure_log = {}

    def update_config(self, config):
        self.config = config
        self.svn_config = config.get("svn", {})
        self.svn_bin = self.svn_config.get("svn_binary", "svn")

    def _load_repo_states(self) -> dict:
        if os.path.exists(self.repo_states_file):
            try:
                with open(self.repo_states_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logging.warning(f"Failed to load repo states: {e}")
        return {}

    def _save_repo_states(self, states):
        target_dir = os.path.dirname(self.repo_states_file)
        with tempfile.NamedTemporaryFile(mode="w", dir=target_dir, encoding="utf-8",
                                         newline="\r\n", delete=False) as file:
            temp_path = file.name
            try:
                json.dump(states, file, indent=2, ensure_ascii=False)
                file.write("\n")
                file.close()
                os.replace(temp_path, self.repo_states_file)
            finally:
                file.close()
                if os.path.exists(temp_path):
                    os.unlink(temp_path)

    def _is_excluded(self, path: str, name: str, exclude_patterns: List[str]) -> bool:
        norm_path = path.replace("\\", "/")
        for pat in exclude_patterns:
            if not pat:
                continue
            # 1. fnmatch 通配符与名字匹配
            if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(norm_path, pat) or fnmatch.fnmatch(norm_path, f"*/{pat}/*") or fnmatch.fnmatch(norm_path, f"*/{pat}"):
                return True
            # 2. 正则表达式匹配
            try:
                if re.search(pat, norm_path, re.IGNORECASE) or re.search(pat, name, re.IGNORECASE):
                    return True
            except re.error:
                pass
        return False

    def discover_repositories(self) -> List[str]:
        """递归扫描发现所有有效的 SVN 工作副本根目录 (精准应用排除过滤规则)"""
        discovered = set()
        exclude_patterns = self.svn_config.get("exclude_patterns", [])

        # 1. 显式指定的路径
        for path in self.svn_config.get("explicit_working_copy_paths", []):
            if os.path.exists(os.path.join(path, ".svn")):
                abs_p = os.path.abspath(path)
                if not self._is_excluded(abs_p, os.path.basename(abs_p), exclude_patterns):
                    discovered.add(abs_p)

        # 2. 递归扫描根目录
        scan_roots = self.svn_config.get("scan_root_dirs", [])
        max_depth = self.svn_config.get("scan_max_depth", 3)

        for root in scan_roots:
            if not os.path.exists(root):
                continue
            root = os.path.abspath(root)
            
            for current_root, dirs, files in os.walk(root):
                rel_path = os.path.relpath(current_root, root)
                depth = 0 if rel_path == "." else len(rel_path.split(os.sep))
                if depth > max_depth:
                    dirs[:] = []
                    continue

                # 原地过滤目录，不深入已排除的子树
                dirs[:] = [d for d in dirs if not self._is_excluded(os.path.join(current_root, d), d, exclude_patterns)]

                if ".svn" in dirs:
                    if not self._is_excluded(current_root, os.path.basename(current_root), exclude_patterns):
                        discovered.add(current_root)
                    dirs[:] = []  # 遇到 SVN 仓库根后不再深入子目录

        return sorted(discovered)

    def _run_svn_cmd(self, args: List[str], cwd: str) -> Optional[str]:
        try:
            cmd = [self.svn_bin, "--non-interactive", *args]
            res = subprocess.run(
                cmd,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=25,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            if res.returncode == 0:
                self.svn_failure_log.pop((cwd, args[0]), None)
                return res.stdout
            error_codes = sorted(set(re.findall(r"\bE\d{6}\b", res.stderr)))
            self._log_svn_failure(cwd, args[0],
                                  f"exit={res.returncode}, codes={','.join(error_codes) or 'unknown'}")
            return None
        except (OSError, subprocess.TimeoutExpired) as error:
            self._log_svn_failure(cwd, args[0], type(error).__name__)
            return None

    def _log_svn_failure(self, cwd, operation, details):
        key = (cwd, operation)
        now = time.monotonic()
        previous = self.svn_failure_log.get(key)
        if previous and details == previous[1] and now - previous[0] < 300:
            return
        self.svn_failure_log[key] = (now, details)
        logging.warning("svn %s failed in %s (%s)", operation, cwd, details)

    def get_latest_revision(self, repo_path: str) -> Optional[int]:
        # The HEAD peg resolves the working-copy path on the server, even for mixed revisions.
        xml_out = self._run_svn_cmd(["log", "--xml", "-l", "1", "-r", "HEAD:0", ".@HEAD"], cwd=repo_path)
        if xml_out is None:
            return None
        try:
            root = ET.fromstring(xml_out)
            if root.tag != "log":
                raise ValueError("Expected an SVN log document")
            entry = root.find("logentry")
            return int(entry.attrib["revision"]) if entry is not None else 0
        except (ET.ParseError, KeyError, ValueError):
            logging.exception("Invalid latest revision response for %s", repo_path)
            return None

    def get_commit_info(self, repo_path: str, revision: int) -> Optional[SVNCommitInfo]:
        commits = self.get_new_commits_for_repo(repo_path, revision, revision)
        if commits is None:
            raise RuntimeError("Could not read commit metadata")
        if not commits:
            return None
        commit = commits[0]
        if not self.matches_author(commit.author):
            return None
        diff = self._run_svn_cmd(["diff", "-c", str(revision), f".@{revision}"], cwd=repo_path)
        if diff is None:
            raise RuntimeError("Could not read committed diff")
        commit.diff_text = diff
        return commit

    def get_new_commits_for_repo(self, repo_path: str, start_rev: int,
                                 end_rev: int) -> Optional[List[SVNCommitInfo]]:
        if start_rev > end_rev:
            return []
        xml_out = self._run_svn_cmd(["log", "-r", f"{start_rev}:{end_rev}",
                                     "-v", "--xml", ".@HEAD"], cwd=repo_path)
        if xml_out is None:
            return None
        try:
            root = ET.fromstring(xml_out)
            if root.tag != "log":
                raise ValueError("Expected an SVN log document")
            commits = [
                SVNCommitInfo(
                    repo_path=repo_path,
                    revision=int(entry.attrib["revision"]),
                    author=entry.findtext("author") or "Unknown",
                    date=entry.findtext("date") or "",
                    message=entry.findtext("msg") or "",
                    changed_files=[
                        {"action": path.get("action", "M"), "path": path.text or ""}
                        for path in entry.findall("./paths/path")
                    ],
                )
                for entry in root.findall("logentry")
            ]
            return sorted((commit for commit in commits if commit.changed_files),
                          key=lambda commit: commit.revision)
        except (ET.ParseError, KeyError, ValueError):
            logging.exception("Invalid SVN history in %s (r%s to r%s)", repo_path, start_rev, end_rev)
            return None

    def matches_author(self, author: str) -> bool:
        """检查提交作者是否符合过滤条件 (若未开启过滤则默认全部放行)"""
        author_filter = self.config.get("author_filter", {})
        if not author_filter.get("enabled", False):
            return True
        
        target_authors = author_filter.get("target_authors", [])
        if not target_authors:
            return True
        
        author_lower = author.strip().lower()
        for t in target_authors:
            if t.strip().lower() == author_lower:
                return True
        return False

    def _scan_repo(self, repo, previous):
        latest = self.get_latest_revision(repo)
        if latest is None or (previous is not None and latest <= previous):
            return None
        if previous is None:
            return latest, [], time.time()
        commits = self.get_new_commits_for_repo(repo, previous + 1, latest)
        if commits is None:
            return None
        return latest, [commit for commit in commits if self.matches_author(commit.author)], time.time()

    def check_for_new_commits(self, queue):
        repos = self.discover_repositories()
        states = dict(self.repo_states)
        with ThreadPoolExecutor(max_workers=6) as pool:
            scans = {pool.submit(self._scan_repo, repo, states.get(repo)): repo for repo in repos}
            for scan in as_completed(scans):
                repo = scans[scan]
                try:
                    result = scan.result()
                    if result is None:
                        continue
                    latest, commits, detected_at = result
                    if commits:
                        queue.enqueue(repo, [(c.revision, c.timestamp() or 0) for c in commits],
                                      "poll", detected_at)
                        logging.info("Detected %s project commits via poll: %s r%s–r%s",
                                     len(commits), repo, commits[0].revision, commits[-1].revision)
                    states[repo] = latest
                except Exception:
                    logging.exception("Could not queue detected commits for %s", repo)
        if states != self.repo_states:
            self._save_repo_states(states)
            self.repo_states = states
