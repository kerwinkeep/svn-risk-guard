"""Local loopback JSON API + static asset server for the WebView2 desktop UI."""
from __future__ import annotations

import argparse
import glob
import json
import mimetypes
import os
import re
import secrets
import sys
import tempfile
import threading
import webbrowser
import xml.etree.ElementTree as ET
from copy import deepcopy
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import commit_watch
import diagnostics
import model_catalog
import system_manager
import updater
from app_version import DEFAULT_GITHUB_REPO, VERSION
from svn_listener import SVNListener

CONFIG_PATH = BASE_DIR / "config.json"
RULES_PATH = BASE_DIR / "ai_rules.md"
LOG_PATH = BASE_DIR / "svn_monitor.log"
WATCH_STATES_PATH = BASE_DIR / "watch_states.json"
REPO_STATES_PATH = BASE_DIR / "repo_states.json"
WEB_UI_DIR = BASE_DIR / "web_ui"

DEFAULT_CONFIG = {
    "svn": {
        "scan_root_dirs": [],
        "explicit_working_copy_paths": [],
        "exclude_patterns": [
            "*.idea*",
            "*build*",
            "*.gradle*",
            "*.git*",
            "*node_modules*",
        ],
        "scan_max_depth": 3,
        "poll_interval_seconds": 10,
        "svn_binary": "svn",
    },
    "rules": {
        "notify_on_all_changes": True,
        "sensitive_path_patterns": [
            r".*ad.*",
            r".*billing.*",
            r".*pay.*",
            r".*splash.*",
            r".*main.*",
            r".*gradle.*",
            r".*AndroidManifest\.xml",
        ],
    },
    "llm_evaluator": {
        "enabled": True,
        "provider": "deepseek",
        "model": "deepseek-flash",
        "api_key": "",
        "api_base": "https://api.deepseek.com",
        "thinking_level": "high",
        "temperature": 0.1,
        "full_context_audit": True,
        "request_timeout": 120,
    },
    "notifications": {
        "toast_enabled": True,
        "play_sound": True,
        "auto_open_report_browser": True,
        "only_high_risk": False,
    },
    "reports": {
        "output_dir": "reports",
    },
    "author_filter": {
        "enabled": False,
        "target_authors": [],
    },
    "updates": {
        "github_repo": DEFAULT_GITHUB_REPO,
        "auto_check": True,
        "download_proxy": "",
    },
    "commit_watches": [],
}

DEFAULT_AI_RULES = """# SVN 代码 AI 自然语言审计规则 (ai_rules.md)

> **审计效率与优先级原则**：
> 1. **核心业务与安全隐患（最高优先级）**：涉及支付、权限、账号安全、核心状态流或关键营收逻辑的缺陷，必须在【综合判定】中标记为【高风险】，并进行严密的状态流推演。
> 2. **常规代码变更（高效原则）**：对于日志、文案、UI 样式微调等常规改动，保持简明扼要的摘要分析，避免过度报警。
> 3. **精准把关原则**：如果代码逻辑合规、无真实 Bug，请在【综合判定】中明确标记为【无风险】。

---

## 1. 安全与凭证合规（高优先级）

- 严禁硬编码敏感 API Key、密码、数据库连接字符串、私钥证书（如 `private_key`、`secret_key`、`access_token`）。
- 严禁引入未校验的高危执行语句（如 `eval()`、`exec()`、`DROP TABLE`、危险的 `rm -rf` 或 SQL 拼接注入）。

---

## 2. 生命周期与资源管理

- 监听器、回调、广播接收器、异步任务及第三方组件必须在对应的销毁生命周期（如 `onDestroy` / `close`）中正确解绑与释放。
- 严格排查跨作用域的静态 Context / View 引用，防止内存泄漏；避免同一容器重复绑定或并发触发重复资源加载。

---

## 3. 性能与并发安全

- 严禁在 UI 主线程执行同步耗时操作（如 `Thread.sleep()`、同步大文件 I/O、同步网络请求）。
- 关注共享状态的并发修改、空指针解引用、异常吞没以及前置条件短路导致核心回调未触发的问题。
"""


def load_config() -> dict:
    defaults = deepcopy(DEFAULT_CONFIG)
    if CONFIG_PATH.is_file():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for section, values in defaults.items():
                    if section not in data:
                        data[section] = values
                    elif isinstance(values, dict) and isinstance(data[section], dict):
                        for k, v in values.items():
                            if k not in data[section]:
                                data[section][k] = v
                if not data.get("updates", {}).get("github_repo") and DEFAULT_GITHUB_REPO:
                    data.setdefault("updates", {})["github_repo"] = DEFAULT_GITHUB_REPO
                return data
        except Exception:
            pass
    return defaults


def save_config_atomic(cfg: dict):
    with tempfile.NamedTemporaryFile(
        mode="w", dir=CONFIG_PATH.parent, encoding="utf-8", newline="\r\n", delete=False
    ) as file:
        pending = Path(file.name)
        try:
            json.dump(cfg, file, indent=2, ensure_ascii=False)
            file.write("\n")
            file.close()
            pending.replace(CONFIG_PATH)
        finally:
            file.close()
            pending.unlink(missing_ok=True)


def read_rules_md() -> str:
    if RULES_PATH.is_file():
        try:
            return RULES_PATH.read_text(encoding="utf-8", errors="replace")
        except Exception:
            pass
    return DEFAULT_AI_RULES


def read_watch_states() -> dict:
    if WATCH_STATES_PATH.is_file():
        try:
            data = json.loads(WATCH_STATES_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def list_monitored_repos(config: dict) -> list[dict]:
    states = {}
    if REPO_STATES_PATH.is_file():
        try:
            loaded = json.loads(REPO_STATES_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                states = loaded
        except Exception:
            pass

    items = []
    seen = set()
    for path, rev in sorted(states.items()):
        norm = os.path.normcase(path)
        if norm in seen:
            continue
        seen.add(norm)
        items.append({
            "path": path,
            "name": os.path.basename(path.rstrip("\\/")) or path,
            "revision": rev,
            "exists": os.path.isdir(path),
        })
    return items


def _resolve_report_dir(config: dict) -> Path:
    r_dir = (config.get("reports", {}) or {}).get("output_dir") or "reports"
    p = Path(r_dir)
    return p if p.is_absolute() else (BASE_DIR / p)


def _detect_report_level(path: Path) -> str:
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:4500]
        m = re.search(r"综合判定</div>\s*<div[^>]*>(HIGH|MEDIUM|LOW|NONE|INCOMPLETE)", head)
        if m:
            return m.group(1)
        m2 = re.search(r"综合风险[:：]\s*(HIGH|MEDIUM|LOW|NONE|INCOMPLETE)", head)
        if m2:
            return m2.group(1)
        for lvl in ("HIGH", "MEDIUM", "LOW", "NONE", "INCOMPLETE"):
            if f"· {lvl}" in head:
                return lvl
    except Exception:
        pass
    return "INFO"


def list_recent_reports(config: dict, limit: int = 30) -> list[dict]:
    r_dir = _resolve_report_dir(config)
    if not r_dir.is_dir():
        return []
    files = sorted(
        glob.glob(str(r_dir / "*.html")),
        key=os.path.getmtime,
        reverse=True,
    )[:limit]
    result = []
    for f in files:
        p = Path(f)
        name = p.name
        m = re.match(r"risk_report_(.+?)_r(\d+)_(\d{8}_\d{6})\.html$", name)
        repo = m.group(1) if m else p.stem
        rev = int(m.group(2)) if m else 0
        stat = p.stat()
        result.append({
            "filename": name,
            "path": str(p),
            "repo": repo,
            "revision": rev,
            "level": _detect_report_level(p),
            "mtime": int(stat.st_mtime),
            "size_kb": round(stat.st_size / 1024, 1),
        })
    return result


def serialize_catalog(catalog: model_catalog.CatalogResult, is_fresh: bool = False) -> dict:
    return {
        "source": catalog.source,
        "provider_id": catalog.provider_id,
        "error": catalog.error,
        "is_fresh": is_fresh,
        "models": [
            {
                "id": m.id,
                "name": m.name,
                "effort_levels": list(m.effort_levels),
                "default_effort": m.default_effort,
                "supports_reasoning": m.supports_reasoning,
                "supports_temperature": m.supports_temperature,
                "source": m.source,
            }
            for m in catalog.models
        ],
    }


def read_log_tail(max_lines: int = 300) -> dict:
    if not LOG_PATH.is_file():
        return {"lines": [], "size_kb": 0}
    try:
        size_kb = round(LOG_PATH.stat().st_size / 1024, 1)
        with LOG_PATH.open("r", encoding="utf-8", errors="ignore") as f:
            lines = [line.rstrip("\r\n") for line in f.readlines()[-max_lines:]]
        return {"lines": lines, "size_kb": size_kb}
    except Exception:
        return {"lines": [], "size_kb": 0}


class ApiState:
    def __init__(self, token: str, mode: str = "control"):
        self.token = token
        self.mode = mode
        self.catalog_lock = threading.Lock()
        self.update_job = updater.UpdateDownloadJob()
        cfg = load_config()
        llm = cfg.get("llm_evaluator", {})
        cat, fresh = model_catalog.load_cached_catalog(
            llm.get("api_base", "https://api.deepseek.com"),
            llm.get("model", "deepseek-flash"),
        )
        self.catalog = cat
        self.catalog_fresh = fresh


def make_handler(state: ApiState):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *args):
            return  # Quiet stdout/stderr

        def _send_bytes(self, body: bytes, content_type: str, status: int = 200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, payload, status: int = 200):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send_bytes(body, "application/json; charset=utf-8", status)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def _check_auth(self) -> bool:
            header_token = self.headers.get("X-Aegis-Token", "")
            if header_token != state.token:
                self._send_json({"error": "Unauthorized"}, 403)
                return False
            return True

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/" or path == "/index.html":
                html_path = WEB_UI_DIR / "index.html"
                if not html_path.is_file():
                    self._send_bytes(b"Missing web_ui/index.html", "text/plain", 404)
                    return
                html_text = html_path.read_text(encoding="utf-8")
                qs = parse_qs(parsed.query)
                mode = qs.get("mode", [state.mode])[0]
                inject = (
                    f"<script>"
                    f"window.__AEGIS_TOKEN__ = {json.dumps(state.token)};"
                    f"window.__AEGIS_MODE__ = {json.dumps(mode)};"
                    f"window.__AEGIS_VERSION__ = {json.dumps(VERSION)};"
                    f"</script>"
                )
                html_text = html_text.replace("<!--__AEGIS_BOOT__-->", inject, 1)
                self._send_bytes(html_text.encode("utf-8"), "text/html; charset=utf-8")
                return

            if path.startswith("/assets/"):
                rel = unquote(path[len("/assets/"):]).lstrip("/\\")
                if ".." in rel:
                    self._send_bytes(b"Forbidden", "text/plain", 403)
                    return
                candidate = WEB_UI_DIR / rel
                if not candidate.is_file() and rel in ("app_icon.png", "app_icon.svg"):
                    candidate = BASE_DIR / rel
                if not candidate.is_file():
                    self._send_bytes(b"Not Found", "text/plain", 404)
                    return
                ctype, _ = mimetypes.guess_type(str(candidate))
                if candidate.suffix == ".svg":
                    ctype = "image/svg+xml"
                elif candidate.suffix == ".js":
                    ctype = "application/javascript; charset=utf-8"
                elif candidate.suffix == ".css":
                    ctype = "text/css; charset=utf-8"
                self._send_bytes(candidate.read_bytes(), ctype or "application/octet-stream")
                return

            if not path.startswith("/api/"):
                self._send_json({"error": "Not Found"}, 404)
                return
            if not self._check_auth():
                return

            try:
                if path == "/api/bootstrap":
                    cfg = load_config()
                    llm = cfg.get("llm_evaluator", {})
                    with state.catalog_lock:
                        cat, fresh = model_catalog.load_cached_catalog(
                            llm.get("api_base", "https://api.deepseek.com"),
                            llm.get("model", "deepseek-flash"),
                        )
                        state.catalog = cat
                        state.catalog_fresh = fresh
                        cat_json = serialize_catalog(cat, fresh)
                    self._send_json({
                        "version": VERSION,
                        "mode": state.mode,
                        "config": cfg,
                        "rules_md": read_rules_md(),
                        "status": system_manager.get_service_status(),
                        "catalog": cat_json,
                        "watch_states": read_watch_states(),
                        "repos": list_monitored_repos(cfg),
                        "reports": list_recent_reports(cfg, limit=25),
                    })
                    return

                if path == "/api/status":
                    cfg = load_config()
                    self._send_json({
                        "status": system_manager.get_service_status(),
                        "watch_states": read_watch_states(),
                        "repos": list_monitored_repos(cfg),
                    })
                    return

                if path == "/api/reports":
                    cfg = load_config()
                    self._send_json({"reports": list_recent_reports(cfg, limit=40)})
                    return

                if path == "/api/logs":
                    self._send_json(read_log_tail(320))
                    return

                if path == "/api/update/progress":
                    self._send_json(state.update_job.snapshot())
                    return

                self._send_json({"error": "Not Found"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_POST(self):
            parsed = urlparse(self.path)
            path = parsed.path
            if not path.startswith("/api/"):
                self._send_json({"error": "Not Found"}, 404)
                return
            if not self._check_auth():
                return

            try:
                body = self._read_json()

                if path == "/api/config/save":
                    cfg = body.get("config")
                    if not isinstance(cfg, dict):
                        self._send_json({"ok": False, "error": "无效的配置对象"}, 400)
                        return
                    watches = cfg.get("commit_watches", [])
                    for idx, rule in enumerate(watches):
                        if rule.get("enabled") and not rule.get("authors"):
                            self._send_json({
                                "ok": False,
                                "error": f"第 {idx + 1} 条已启用的提交提醒缺少提交者用户名",
                                "watch_index": idx,
                            }, 400)
                            return
                    # Merge into existing file to preserve any unmanaged keys safely
                    existing = load_config()
                    for k, v in cfg.items():
                        existing[k] = v
                    save_config_atomic(existing)

                    rules_md = body.get("rules_md")
                    if isinstance(rules_md, str) and rules_md.strip():
                        RULES_PATH.write_text(
                            rules_md.strip() + "\n", encoding="utf-8", newline="\r\n"
                        )
                    self._send_json({"ok": True})
                    return

                if path == "/api/rules/default":
                    self._send_json({"rules_md": DEFAULT_AI_RULES})
                    return

                if path == "/api/service/start":
                    ok = system_manager.start_service()
                    self._send_json({"ok": ok, "status": system_manager.get_service_status()})
                    return

                if path == "/api/service/stop":
                    ok = system_manager.stop_service()
                    self._send_json({"ok": ok, "status": system_manager.get_service_status()})
                    return

                if path == "/api/service/restart":
                    ok = system_manager.restart_service()
                    self._send_json({"ok": ok, "status": system_manager.get_service_status()})
                    return

                if path == "/api/models/catalog":
                    api_base = str(body.get("api_base") or "https://api.deepseek.com").strip()
                    api_key = str(body.get("api_key") or "").strip()
                    current_model = str(body.get("current_model") or "").strip()
                    force = bool(body.get("force_refresh", False))
                    use_cache_only = bool(body.get("cache_only", False))

                    if use_cache_only:
                        cat, fresh = model_catalog.load_cached_catalog(api_base, current_model)
                    else:
                        cat = model_catalog.resolve_catalog(
                            api_base=api_base,
                            api_key=api_key,
                            current_model=current_model,
                            allow_public_catalog=True,
                            force_refresh=force,
                            timeout=12,
                        )
                        fresh = cat.source != "fallback"
                    with state.catalog_lock:
                        state.catalog = cat
                        state.catalog_fresh = fresh
                    self._send_json({"catalog": serialize_catalog(cat, fresh)})
                    return

                if path == "/api/models/effort":
                    api_base = str(body.get("api_base") or "https://api.deepseek.com").strip()
                    model_id = str(body.get("model_id") or "").strip()
                    current_effort = str(body.get("current_effort") or "").strip()
                    with state.catalog_lock:
                        cat = state.catalog
                    levels, default_effort, source, supports_temp = model_catalog.get_model_effort_info(
                        cat, model_id, api_base
                    )
                    picked = model_catalog.pick_best_effort(current_effort, levels, default_effort) if levels else ""
                    self._send_json({
                        "effort_levels": levels,
                        "default_effort": default_effort,
                        "picked_effort": picked,
                        "source": source,
                        "supports_temperature": supports_temp,
                    })
                    return

                if path == "/api/ai/test":
                    res = system_manager.test_deepseek_api(
                        str(body.get("api_key") or "").strip(),
                        str(body.get("api_base") or "https://api.deepseek.com").strip(),
                        str(body.get("model") or "deepseek-flash").strip(),
                        str(body.get("thinking_level") or "").strip(),
                    )
                    self._send_json(res)
                    return

                if path == "/api/svn/discover":
                    cfg = body.get("config") or load_config()
                    listener = SVNListener(cfg)
                    paths = listener.discover_repositories()
                    self._send_json({
                        "repos": [
                            {"path": p, "name": os.path.basename(p.rstrip("\\/")) or p}
                            for p in paths
                        ]
                    })
                    return

                if path == "/api/svn/detect-authors":
                    cfg = body.get("config") or load_config()
                    listener = SVNListener(cfg)
                    repos = listener.discover_repositories()
                    found = set()
                    for r in repos[:8]:
                        out = listener._run_svn_cmd(["log", "-l", "15", "--xml"], cwd=r)
                        if out:
                            try:
                                root_el = ET.fromstring(out)
                                for entry in root_el.findall("logentry"):
                                    a = entry.findtext("author")
                                    if a and a.strip():
                                        found.add(a.strip())
                            except Exception:
                                pass
                    self._send_json({"authors": sorted(found)})
                    return

                if path == "/api/watch/lookup-folder":
                    folder = str(body.get("path") or "").strip()
                    if not folder or not os.path.isdir(folder):
                        self._send_json({"ok": False, "error": "目录不存在"}, 400)
                        return
                    client = SVNListener(load_config())
                    url = client._run_svn_cmd(["info", "--show-item", "url", "."], folder)
                    if not url:
                        self._send_json({"ok": False, "error": "所选目录不是有效的 SVN 工作副本"}, 400)
                        return
                    url = url.strip().rstrip("/")
                    self._send_json({
                        "ok": True,
                        "url": url,
                        "path": folder.replace("/", "\\"),
                        "card_key": commit_watch.card_key(url),
                        "label": commit_watch.label(url),
                    })
                    return

                if path == "/api/watch/validate-url":
                    url = str(body.get("url") or "").strip().rstrip("/")
                    if not commit_watch.valid_url(url):
                        self._send_json({"ok": False, "error": "请输入有效的 SVN 地址（请勿包含明文密码）"}, 400)
                        return
                    self._send_json({
                        "ok": True,
                        "url": url,
                        "card_key": commit_watch.card_key(url),
                        "label": commit_watch.label(url),
                    })
                    return

                if path == "/api/watch/recent-authors":
                    url = str(body.get("url") or "").strip().rstrip("/")
                    client = SVNListener(load_config())
                    entries = commit_watch.history(client, url, limit=100)
                    names = list(dict.fromkeys(a for _, a, _ in entries if a))[:12]
                    self._send_json({"authors": names})
                    return

                if path == "/api/audit/run":
                    repo_path = str(body.get("repo_path") or "").strip()
                    audit_mode = str(body.get("audit_mode") or "full_ad").strip()
                    if audit_mode not in ("full_ad", "diff"):
                        audit_mode = "full_ad"
                    if not repo_path or not os.path.isdir(repo_path):
                        self._send_json({"ok": False, "error": "请选择有效的本地项目目录"}, 400)
                        return
                    from manual_checker import ManualChecker
                    ManualChecker().run_check_async(repo_path, audit_mode=audit_mode)
                    self._send_json({"ok": True})
                    return

                if path == "/api/reports/open":
                    target = str(body.get("path") or "").strip()
                    if target and os.path.isfile(target):
                        try:
                            webbrowser.open(Path(target).resolve().as_uri())
                        except Exception:
                            os.startfile(target)
                    else:
                        r_dir = _resolve_report_dir(load_config())
                        r_dir.mkdir(parents=True, exist_ok=True)
                        os.startfile(str(r_dir))
                    self._send_json({"ok": True})
                    return

                if path == "/api/logs/open":
                    if LOG_PATH.is_file():
                        os.startfile(str(LOG_PATH))
                    self._send_json({"ok": True})
                    return

                if path == "/api/system/integration":
                    action = str(body.get("action") or "")
                    actions = {
                        "autostart_on": system_manager.enable_autostart,
                        "autostart_off": system_manager.disable_autostart,
                        "desktop_add": system_manager.create_desktop_shortcut,
                        "desktop_remove": system_manager.remove_desktop_shortcut,
                        "startmenu_add": lambda: system_manager.create_start_menu_shortcut() and system_manager.register_aumid(),
                        "startmenu_remove": system_manager.remove_start_menu_shortcut,
                        "hook_install": system_manager.install_tortoisesvn_hook,
                        "hook_uninstall": system_manager.uninstall_tortoisesvn_hook,
                    }
                    fn = actions.get(action)
                    if not fn:
                        self._send_json({"ok": False, "error": "未知操作"}, 400)
                        return
                    ok = bool(fn())
                    self._send_json({"ok": ok, "status": system_manager.get_service_status()})
                    return

                if path == "/api/system/diagnostics":
                    check_svn = bool(body.get("check_svn", False))
                    check_ai = bool(body.get("check_ai", False))
                    checks = diagnostics.run_checks(check_svn=check_svn, check_ai=check_ai)
                    report_md = diagnostics.render_report(checks)
                    try:
                        (BASE_DIR / "diagnostics-report.md").write_text(
                            report_md, encoding="utf-8", newline="\r\n"
                        )
                    except OSError:
                        pass
                    self._send_json({
                        "checks": [
                            {"status": c.status, "name": c.name, "detail": c.detail}
                            for c in checks
                        ]
                    })
                    return

                if path == "/api/system/upgrade-inspect":
                    import upgrade
                    zpath = str(body.get("zip_path") or "").strip()
                    info = upgrade.inspect_release_zip(zpath)
                    self._send_json({"ok": True, "current_version": VERSION, **info})
                    return

                if path == "/api/system/upgrade-apply":
                    import upgrade
                    zpath = str(body.get("zip_path") or "").strip()
                    upgrade.spawn_detached_upgrade(zpath, BASE_DIR)
                    self._send_json({"ok": True})
                    return

                if path == "/api/update/check":
                    cfg = load_config()
                    repo = str(body.get("github_repo") or cfg.get("updates", {}).get("github_repo") or DEFAULT_GITHUB_REPO).strip()
                    res = updater.check_github_update(repo, current_version=VERSION)
                    self._send_json(res)
                    return

                if path == "/api/update/start":
                    cfg = load_config()
                    zip_url = str(body.get("zip_url") or "").strip()
                    sha_url = str(body.get("sha256_url") or "").strip()
                    ver = str(body.get("version") or "").strip()
                    proxy = str(body.get("download_proxy") if "download_proxy" in body else cfg.get("updates", {}).get("download_proxy") or "").strip()
                    if not zip_url:
                        self._send_json({"ok": False, "error": "缺少安装包下载地址"}, 400)
                        return
                    started = state.update_job.start(
                        zip_url=zip_url,
                        version=ver,
                        target_dir=BASE_DIR,
                        sha256_url=sha_url,
                        download_proxy=proxy,
                    )
                    self._send_json({"ok": started, "progress": state.update_job.snapshot()})
                    return

                if path == "/api/system/uninstall":
                    res = system_manager.nuclear_uninstall(
                        clean_reports=bool(body.get("clean_reports", False)),
                        clean_logs=bool(body.get("clean_logs", True)),
                    )
                    self._send_json({"ok": True, "results": res})
                    return

                if path == "/api/wizard/install":
                    import installer_wizard
                    failures = installer_wizard.configure_install(
                        str(body.get("api_key") or "").strip(),
                        str(body.get("model") or "deepseek-flash").strip(),
                        str(body.get("thinking_level") or "").strip(),
                        str(body.get("scan_dir") or "").strip(),
                        int(body.get("poll_interval") or 10),
                        body.get("options") or {},
                    )
                    self._send_json({"ok": True, "failures": failures})
                    return

                self._send_json({"error": "Not Found"}, 404)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)

    return Handler


def start_server(mode: str = "control", token: str | None = None):
    token = token or secrets.token_urlsafe(24)
    state = ApiState(token=token, mode=mode)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    port = server.server_address[1]
    return server, port, token


def main():
    parser = argparse.ArgumentParser(description="SVN Risk Guard Local UI API Server")
    parser.add_argument("--mode", default="control", choices=("control", "wizard"))
    parser.add_argument("--token", default="")
    args = parser.parse_args()

    server, port, token = start_server(mode=args.mode, token=args.token or None)
    # Emit ready line for the native C# WebView2 host to read on stdout.
    sys.stdout.write(json.dumps({"port": port, "token": token}) + "\n")
    sys.stdout.flush()
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
