"""Read-only SVN subscriptions, independent of the audit queue."""
import hashlib
import logging
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlsplit, unquote

from notifier import WindowsNotifier
from svn_listener import SVNListener

REFRESH_SECONDS = 30
QUIET_SECONDS = 60
BASE = Path(__file__).resolve().parent


def authors(raw):
    unique = {}
    for name in re.split(r"[,，;；\r\n]+", raw):
        if name.strip():
            unique.setdefault(name.strip().casefold(), name.strip())
    return list(unique.values())


def valid_url(url):
    try:
        parts = urlsplit(url)
        port = parts.port
        return (port != 0 and url.startswith(("https://", "http://", "svn://", "svn+ssh://", "file:///"))
                and (parts.hostname or parts.scheme == "file") and parts.password is None
                and not parts.query and not parts.fragment and not re.search(r"[\s\x00-\x1f]", url))
    except ValueError:
        return False


def label(url):
    parts = url.rstrip("/").split("/")
    return unquote("/".join(parts[-2:]) if parts[-1] in ("trunk", "branches", "tags") else parts[-1])


def card_key(url):
    """One display identity per watched SVN URL, independent of rule and checkout."""
    parts = urlsplit(url)
    port = parts.port
    if port == {"http": 80, "https": 443, "svn": 3690, "svn+ssh": 22}.get(parts.scheme):
        port = None
    path = unquote(parts.path).rstrip("/")
    if parts.scheme == "file":
        path = path.casefold()
    identity = (parts.scheme, parts.hostname or "", port, path)
    return hashlib.sha256(repr(identity).encode("utf8")).hexdigest()[:32]


def matches(rule, author):
    names = {s.strip().casefold() for s in rule["authors"] if s.strip()}
    found = author.strip().casefold() in names
    return bool(names) and (found if rule["mode"] == "include" else
                            rule["mode"] == "exclude" and not found)


def history(listener, url, previous=None, limit=1, revision=None):
    if not valid_url(url):
        raise ValueError("无效的 SVN 地址")
    # Ascending ranges only after checking HEAD. HEAD may equal the previous revision.
    args = ["log", "--xml", "-r", "HEAD:0", "-l", str(limit)] if previous is None else [
        "log", "--xml", "-r", f"{previous + 1}:HEAD"]
    if revision is not None:
        args = ["log", "--xml", "-r", str(revision)]
    xml = listener._run_svn_cmd([*args, "--", url + "@HEAD"], str(BASE))
    if not xml:
        raise OSError("无法读取远端日志")
    root = ET.fromstring(xml)
    if root.tag != "log":
        raise ValueError("无效的 SVN 日志")
    return [(int(e.attrib["revision"]), (e.findtext("author") or "").strip(),
             " ".join((e.findtext("msg") or "").split())) for e in root.findall("logentry")]


def working_copy_details(listener, path):
    """Return (url, base_revision, depth) for a working copy directory, or None."""
    if not path or not Path(path).is_dir():
        return None
    xml = listener._run_svn_cmd(["info", "--xml", "."], path)
    try:
        entry = ET.fromstring(xml or "").find("entry")
        if entry is not None and entry.get("kind") == "dir":
            depth = (entry.findtext("wc-info/depth") or "infinity").strip()
            return entry.findtext("url", "").rstrip("/"), int(entry.attrib["revision"]), depth
    except (ET.ParseError, KeyError, ValueError):
        pass
    return None


def working_copy(listener, path):
    """Use the selected directory BASE, never the last-changed or highest file revision."""
    details = working_copy_details(listener, path)
    return (details[0], details[1]) if details else None


def working_copy_up_to_date(listener, path, remote_revision):
    """Return True only when a full-depth working copy has zero unpulled server changes at >= remote_revision."""
    if not path or not Path(path).is_dir() or not remote_revision:
        return False
    xml = listener._run_svn_cmd(["status", "--xml", "-u", "--ignore-externals", "."], path)
    if not xml:
        return False
    try:
        root = ET.fromstring(xml)
        target = root.find("target")
        against = target.find("against") if target is not None else None
        if against is None or int(against.attrib["revision"]) < int(remote_revision):
            return False
        for repos_status in target.findall(".//repos-status"):
            item = (repos_status.get("item") or "none").strip()
            props = (repos_status.get("props") or "none").strip()
            if item != "none" or props != "none":
                return False
        return True
    except (ET.ParseError, KeyError, ValueError):
        return False


class CommitWatch:
    def __init__(self, path=BASE / "watch_states.json"):
        self.listener = SVNListener({})
        self.listener.repo_states_file = str(path)
        self.states = self.listener._load_repo_states()
        # Keep commit text in memory only. Persist timing alongside the revision.
        self.latest = {}
        self.copies = {}
        self.next_discovery = 0

    def resolve_rules(self, rules):
        # Old subscriptions stored just the URL. Never guess between two checkouts.
        if any(not r.get("path") for r in rules) and time.monotonic() >= self.next_discovery:
            paths = self.listener.discover_repositories()
            self.copies = {}
            with ThreadPoolExecutor(max_workers=4) as pool:
                for path, info in zip(paths, pool.map(lambda p: working_copy(self.listener, p), paths)):
                    if info:
                        self.copies.setdefault(info[0], []).append(path)
            self.next_discovery = time.monotonic() + 300
        for rule in rules:
            paths = self.copies.get(rule["url"], [])
            if not rule.get("path") and len(paths) == 1:
                rule = dict(rule, path=paths[0])
            yield rule

    def local_revision(self, rule, remote_revision=None):
        details = working_copy_details(self.listener, rule.get("path"))
        if not details or details[0] != rule["url"]:
            return None
        _, base_rev, depth = details
        if (remote_revision is not None and base_rev < remote_revision and depth == "infinity"
                and working_copy_up_to_date(self.listener, rule.get("path"), remote_revision)):
            return remote_revision
        return base_rev

    def scan(self, rule):
        url = rule["url"]
        old = self.states.get(rule["id"], {})
        previous = old.get("revision")
        if previous is None and rule.get("path"):
            previous = self.local_revision(rule)
            if previous is None:
                logging.warning("Watch %s has no verified local revision", rule["id"])
        head = history(self.listener, url)
        latest = head[0][0] if head else 0
        if previous is None or latest <= previous:
            return max(old.get("revision", 0), latest), []
        entries = head if latest == previous + 1 else history(self.listener, url, previous)
        if not entries or max(r for r, _, _ in entries) < latest:
            raise ValueError("Incomplete SVN history")
        return max(r for r, _, _ in entries), [
            entry for entry in sorted(entries) if entry[0] > previous and matches(rule, entry[1])]

    def notify(self, rule, state, entries):
        key = rule["id"]
        local = self.local_revision(rule, remote_revision=state.get("revision"))
        now = time.time()
        if local is not None:
            if local > state.get("local", local):
                state["updated"] = True
            state["local"] = local
            state["path"] = rule["path"]
            if state.get("popup_revision", local + 1) <= local:
                state.pop("popup_revision", None)
            if state.get("candidate", local + 1) <= local:
                state.pop("candidate", None)
                self.latest.pop(key, None)
            entries = [e for e in entries if e[0] > local]
        else:
            state.pop("local", None)
            state.pop("path", None)

        previous_match = state.get("matched_at")
        if entries:
            self.latest[key] = entries[-1]
            state["candidate"] = entries[-1][0]
            state["matched_at"] = now
        candidate = state.get("candidate")
        shown = state.get("shown")
        if shown is not None and local is not None and shown <= local and not candidate:
            WindowsNotifier.clear_watch(card_key(rule["url"]))
            state.pop("shown", None)
        if candidate is None:
            return

        # Pulling past the last popup starts a new batch, even when a newer
        # revision was already silently displayed or is still in the throttle window.
        if local is not None:
            popup = ("popup_revision" not in state or
                     (state.get("updated", False) and candidate > state["popup_revision"]))
        else:
            if entries and (previous_match is None or not 0 <= now - previous_match < QUIET_SECONDS):
                state["needs_popup"] = True
            popup = state.get("needs_popup", False)
        elapsed = now - state.get("sent_at", now - REFRESH_SECONDS)
        if not popup and (shown == candidate or 0 <= elapsed < REFRESH_SECONDS):
            return

        entry = self.latest.get(key)
        if not entry or entry[0] != candidate:
            # After a restart recover only the revision number stored on disk.
            records = history(self.listener, rule["url"], revision=candidate)
            entry = next((e for e in records if e[0] == candidate), None)
        if not entry or not matches(rule, entry[1]):
            state.pop("candidate", None)
            self.latest.pop(key, None)
            return
        rev, name, body = entry
        project = " ".join(label(rule["url"]).split())[:42]
        author = " ".join(name.split())[:48] or "未知作者"
        ok = WindowsNotifier.send_toast(
            f"{project}  ·  SVN 有新提交",
            f"{author}  ·  r{rev}\n{body[:120] or '未填写提交说明'}",
            tag="latest", group="watch-" + card_key(rule["url"]), suppress_popup=not popup,
            play_sound=popup and self.listener.config.get("notifications", {}).get("play_sound", True),
            working_copy=rule.get("path") or state.get("path"))
        if ok:
            state.update(shown=rev, sent_at=time.time())
            state.pop("needs_popup", None)
            if popup:
                state["popup_revision"] = rev
                state.pop("updated", None)

    def poll(self, config):
        self.listener.update_config(config)
        prefs = config.get("notifications", {})
        rules = [r for r in config.get("commit_watches", []) if r.get("enabled")
                 and r.get("authors") and r.get("id") and valid_url(r.get("url", ""))]
        rules = list(self.resolve_rules(rules))
        states = {}
        detected = []
        enabled = prefs.get("toast_enabled", True)
        active = {r["id"] for r in rules} if enabled else set()
        self.latest = {k: v for k, v in self.latest.items() if k in active}
        with ThreadPoolExecutor(max_workers=5) as pool:
            tasks = {pool.submit(self.scan, r): r for r in rules}
            for future in as_completed(tasks):
                rule = tasks[future]
                key = rule["id"]
                try:
                    revision, entries = future.result()
                    state = states[key] = {**self.states.get(key, {}), "revision": revision}
                    state.pop("error", None)
                    if enabled:
                        detected.append((rule, state, entries))
                    else:
                        states[key] = {"revision": revision}
                except Exception as exc:
                    states[key] = {**self.states.get(key, {}), "error": True}
                    if not self.states.get(key, {}).get("error"):
                        logging.warning("Watch %s unavailable (%s)", key, type(exc).__name__)
        # Recheck BASE immediately before delivery, after all remote requests.
        for rule, state, entries in detected:
            try:
                self.notify(rule, state, entries)
            except Exception:
                logging.exception("Watch notification failed for %s", rule["id"])
                states[rule["id"]] = self.states.get(rule["id"], {})
        if states != self.states:
            self.listener._save_repo_states(states)
            self.states = states


def watch_loop(load, stopped):
    watcher = CommitWatch()
    while not stopped.is_set():
        started = time.monotonic()
        interval = 10
        try:
            config = load()
            interval = max(3, config.get("svn", {}).get("poll_interval_seconds", 10))
            watcher.poll(config)
        except Exception:
            logging.exception("Commit watch failed")
        stopped.wait(max(1, started + interval - time.monotonic()))
